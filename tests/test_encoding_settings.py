import unittest
from types import SimpleNamespace

import QualityScaler as q

class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value

def make_state(quality="50000", keyframe="Auto", bitrate="192", extra_args="", **preferences):
    state = SimpleNamespace(
        preferences                = q.UserPreferences(**preferences),
        selected_quality_value     = FakeVar(quality),
        selected_keyframe_interval = FakeVar(keyframe),
        selected_audio_bitrate     = FakeVar(bitrate),
        selected_extra_args        = FakeVar(extra_args),
    )
    return state

class EncoderArgsTests(unittest.TestCase):
    def test_default_settings_reproduce_the_previous_fixed_command(self):
        settings = q.EncodingSettings()

        self.assertEqual(
            q.build_video_encoder_args(settings),
            ["-c:v", "libx264", "-b:v", "50000k", "-preset", "medium"],
        )
        self.assertEqual(q.build_audio_encoder_args(settings), ["-c:a", "copy"])
        self.assertEqual(q.build_pixel_format(settings), "yuv420p")
        self.assertEqual(q.build_keyframe_interval(settings, 23.976), 24)
        self.assertEqual(q.build_movflags_args(settings, ".mkv"), [])
        self.assertEqual(q.build_movflags_args(settings, ".mp4"), ["-movflags", "+faststart"])

    def test_each_encoder_uses_its_own_quality_flag(self):
        cases = {
            q.EncodingSettings(encoder="x264", quality_mode="CRF", quality_value=18, preset="slow", tune="film"):
                ["-c:v", "libx264", "-crf", "18", "-preset", "slow", "-tune", "film"],
            q.EncodingSettings(encoder="h264_nvenc", quality_mode="CQ", quality_value=21, preset="p6", tune="hq"):
                ["-c:v", "h264_nvenc", "-rc", "vbr", "-cq", "21", "-b:v", "0", "-preset", "p6", "-tune", "hq"],
            q.EncodingSettings(encoder="hevc_amf", quality_mode="QP", quality_value=24, preset="balanced"):
                ["-c:v", "hevc_amf", "-rc", "cqp", "-qp_i", "24", "-qp_p", "24", "-quality", "balanced"],
            q.EncodingSettings(encoder="h264_qsv", quality_mode="ICQ", quality_value=23, preset="slow"):
                ["-c:v", "h264_qsv", "-global_quality", "23", "-preset", "slow"],
        }
        for settings, expected in cases.items():
            with self.subTest(encoder=settings.encoder):
                self.assertEqual(q.build_video_encoder_args(settings), expected)

    def test_x264_fallback_rewrites_hardware_specific_settings(self):
        nvenc = q.EncodingSettings(encoder="h264_nvenc", quality_mode="CQ", quality_value=21, preset="p6", tune="hq")

        args = q.build_video_encoder_args(nvenc, "x264")

        self.assertEqual(args[:2], ["-c:v", "libx264"])
        self.assertEqual(args[args.index("-crf") + 1], "21")
        self.assertEqual(args[args.index("-preset") + 1], "medium")
        self.assertNotIn("-tune", args)

    def test_out_of_range_quality_is_clamped(self):
        bitrate = q.EncodingSettings(quality_mode="Bitrate", quality_value=999999)
        self.assertEqual(q.build_video_encoder_args(bitrate)[3], "200000k")

        crf = q.EncodingSettings(encoder="x264", quality_mode="CRF", quality_value=99)
        self.assertEqual(q.build_video_encoder_args(crf)[3], "51")

    def test_unsupported_preset_falls_back_to_the_encoder_default(self):
        settings = q.EncodingSettings(encoder="hevc_nvenc", preset="veryslow")
        args = q.build_video_encoder_args(settings)
        self.assertEqual(args[args.index("-preset") + 1], "p5")

    def test_audio_args_follow_the_selected_audio_codec(self):
        self.assertEqual(q.build_audio_encoder_args(q.EncodingSettings(audio_codec="None")), ["-an"])
        self.assertEqual(q.build_audio_encoder_args(q.EncodingSettings(audio_codec="Copy")), ["-c:a", "copy"])
        self.assertEqual(
            q.build_audio_encoder_args(q.EncodingSettings(audio_codec="AAC", audio_bitrate=320)),
            ["-c:a", "aac", "-b:a", "320k"],
        )
        self.assertEqual(q.build_audio_encoder_args(q.EncodingSettings(audio_codec="FLAC")), ["-c:a", "flac"])

    def test_keyframe_interval_accepts_auto_and_explicit_values(self):
        self.assertEqual(q.build_keyframe_interval(q.EncodingSettings(), 25.0), 25)
        self.assertEqual(q.build_keyframe_interval(q.EncodingSettings(keyframe_interval="250"), 25.0), 250)
        self.assertEqual(q.build_keyframe_interval(q.EncodingSettings(keyframe_interval="nonsense"), 30.0), 30)

class ValidationTests(unittest.TestCase):
    def test_audio_codec_must_fit_the_container(self):
        self.assertIsNone(q.validate_audio_container(".mp4", "AAC"))
        self.assertIn("Opus", q.validate_audio_container(".mp4", "Opus"))
        self.assertIn("PCM", q.validate_audio_container(".mp4", "PCM"))

    def test_one_shot_encoder_tunes_have_no_tune_option(self):
        self.assertEqual(q.ENCODER_PROFILES["h264_amf"].tunes, ())
        self.assertNotIn("-tune", q.build_video_encoder_args(q.EncodingSettings(encoder="h264_amf", tune="film")))

class ConvertTabSettingsTests(unittest.TestCase):
    def setUp(self):
        self.saved_state = q.app_state

    def tearDown(self):
        q.app_state = self.saved_state

    def test_settings_are_read_from_the_convert_tab(self):
        q.app_state = make_state(
            quality="18", keyframe="250", bitrate="320", extra_args="-x264-params keyint=250",
            video_codec="x264", codec_quality_mode="CRF", codec_preset="slow",
            codec_tune="film", pixel_format="yuv444p", audio_codec="AAC", faststart=False,
        )

        settings = q.encoding_settings_from_ui(strict=True)

        self.assertEqual(settings.encoder, "x264")
        self.assertEqual((settings.quality_mode, settings.quality_value), ("CRF", 18))
        self.assertEqual((settings.preset, settings.tune), ("slow", "film"))
        self.assertEqual(settings.extra_args, ("-x264-params", "keyint=250"))
        self.assertFalse(settings.faststart)

    def test_invalid_values_raise_in_strict_mode_and_fall_back_otherwise(self):
        q.app_state = make_state(quality="high", bitrate="lots")

        with self.assertRaises(ValueError) as context:
            q.encoding_settings_from_ui(strict=True)
        self.assertIn("Quality value", str(context.exception))

        tolerant = q.encoding_settings_from_ui(strict=False)
        self.assertEqual(tolerant.quality_value, 50000)

    def test_broken_extra_args_are_reported(self):
        q.app_state = make_state(quality="50000", extra_args='-metadata "unterminated')
        with self.assertRaises(ValueError):
            q.encoding_settings_from_ui(strict=True)

class EncodingPreferencesTests(unittest.TestCase):
    def test_normalize_aligns_saved_values_with_the_encoder(self):
        preferences = q.UserPreferences(video_codec="h264_nvenc", codec_quality_mode="CRF",
                                        codec_quality_value="18", codec_preset="veryslow",
                                        codec_tune="film")

        q.normalize_encoding_preferences(preferences)

        self.assertEqual((preferences.codec_quality_mode, preferences.codec_quality_value), ("CQ", "23"))
        self.assertEqual((preferences.codec_preset, preferences.codec_tune), ("p5", "Auto"))

    def test_normalize_keeps_valid_values(self):
        preferences = q.UserPreferences(video_codec="x265", codec_quality_mode="CRF",
                                        codec_quality_value="20", codec_preset="slow", codec_tune="grain")

        q.normalize_encoding_preferences(preferences)

        self.assertEqual((preferences.codec_quality_mode, preferences.codec_quality_value), ("CRF", "20"))
        self.assertEqual((preferences.codec_preset, preferences.codec_tune), ("slow", "grain"))

    def test_signature_changes_with_the_encoding(self):
        base   = q.EncodingSettings()
        other  = q.EncodingSettings(preset="veryslow")
        self.assertNotEqual(base.signature(), other.signature())
        self.assertEqual(base.signature(), q.EncodingSettings().signature())

class ProcessingConfigTests(unittest.TestCase):
    def setUp(self):
        self.saved_state = q.app_state

    def tearDown(self):
        q.app_state = self.saved_state

    def install(self, audio_codec, extension):
        preferences = q.UserPreferences(video_codec="x264", audio_codec=audio_codec,
                                        video_extension=extension)
        q.app_state = SimpleNamespace(
            preferences                 = preferences,
            info_message                = FakeVar("Ready"),
            selected_input_resize_factor  = FakeVar("50"),
            selected_output_resize_factor = FakeVar("100"),
            selected_VRAM_limiter         = FakeVar("4"),
            selected_output_path          = FakeVar(q.OUTPUT_PATH_CODED),
            selected_quality_value        = FakeVar("50000"),
            selected_keyframe_interval    = FakeVar("Auto"),
            selected_audio_bitrate        = FakeVar("192"),
            selected_extra_args           = FakeVar(""),
            selected_file_list            = [],
            source_root                   = None,
            file_widget                   = SimpleNamespace(get_selected_file_list=lambda: ["clip.mp4"]),
        )

    def test_audio_codec_incompatible_with_container_blocks_the_run(self):
        self.install("Opus", ".mp4")

        self.assertIsNone(q.build_processing_config())
        self.assertIn("Opus", q.app_state.info_message.get())

    def test_compatible_audio_codec_builds_the_config_with_encoding_settings(self):
        self.install("AAC", ".mp4")

        config = q.build_processing_config()

        self.assertIsNotNone(config)
        self.assertEqual(config.selected_encoding.encoder, "x264")
        self.assertEqual((config.selected_encoding.audio_codec, config.selected_encoding.quality_value), ("AAC", 50000))

if __name__ == "__main__":
    unittest.main()
