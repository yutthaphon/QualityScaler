import os
import tempfile
import unittest

import numpy as np

import QualityScaler as q
import quality_scaler_workflows as wf
from quality_scaler_runtime import process_in_order


class ModelDiscoveryAndWorkflowTests(unittest.TestCase):
    def test_discovers_all_18_models_with_accurate_scales(self):
        discovered = wf.discover_onnx_models(q.AI_ONNX_DIR)
        expected_ids = {
            "BroadcastToStudiox1",
            "AniSD_DB_SPANx1",
            "AniSD_AC_SPANx2",
            "AniSD_DC_SPANx2",
            "AniSD_SPANx2",
            "AniSD_AC_RPLKSRx2",
            "Fallin_CUGAN_Softx2",
            "Ani4Kv2_Compactx2",
            "RealESRGAN_Anime6Bx4",
            "LVAx2",
            "RealESR_Gx4",
            "RealESR_Ax4",
            "BSRGANx2",
            "BSRGANx4",
            "RealESRGANx4",
            "MSharpx4",
            "IRCNN_Mx1",
            "IRCNN_Lx1",
        }
        self.assertTrue(expected_ids.issubset(discovered.keys()), f"Missing: {expected_ids - set(discovered.keys())}")
        self.assertEqual(discovered["BroadcastToStudiox1"].scale, 1)
        self.assertEqual(discovered["AniSD_DB_SPANx1"].scale, 1)
        self.assertEqual(discovered["AniSD_AC_SPANx2"].scale, 2)
        self.assertEqual(discovered["AniSD_AC_RPLKSRx2"].scale, 2)
        self.assertEqual(discovered["Fallin_CUGAN_Softx2"].scale, 2)
        self.assertEqual(discovered["Ani4Kv2_Compactx2"].scale, 2)
        self.assertEqual(discovered["RealESRGAN_Anime6Bx4"].scale, 4)

    def test_tinysr_components_hidden_and_exposed_only_when_complete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            enc = os.path.join(tmpdir, "tinysr_vae_encoder_fp16.onnx")
            tr = os.path.join(tmpdir, "tinysr_transformer_int8.onnx")
            dec = os.path.join(tmpdir, "tinysr_vae_decoder_fp16.onnx")
            open(enc, "wb").close()
            partial = wf.discover_onnx_models(tmpdir)
            self.assertNotIn("TinySRx4", partial)
            self.assertEqual(partial, {})

            open(tr, "wb").close()
            open(dec, "wb").close()
            complete = wf.discover_onnx_models(tmpdir)
            self.assertEqual(list(complete.keys()), ["TinySRx4"])
            self.assertEqual(complete["TinySRx4"].scale, 4)

    def test_chain_scale_factor_multiplies_stages(self):
        self.assertEqual(q.get_model_upscale_factor("AniSD_DB_SPANx1+AniSD_AC_RPLKSRx2+AniSD_SPANx2+Ani4Kv2_Compactx2"), 8)
        self.assertEqual(q.get_model_upscale_factor("BroadcastToStudiox1+AniSD_AC_SPANx2+Ani4Kv2_Compactx2"), 4)
        self.assertEqual(q.get_model_upscale_factor("Fallin_CUGAN_Softx2+RealESR_Ax4"), 8)
        self.assertEqual(q.get_model_upscale_factor("BSRGANx2"), 2)

    def test_short_chain_tag_keeps_paths_compact(self):
        tag_wf = wf.build_short_chain_tag("A+B+C+D", "cel_anime_4k")
        self.assertEqual(tag_wf, "cel_anime_4k")
        tag_custom = wf.build_short_chain_tag("AniSD_DB_SPANx1+AniSD_AC_RPLKSRx2+AniSD_SPANx2+Ani4Kv2_Compactx2", "Custom")
        self.assertLessEqual(len(tag_custom), 30)
        self.assertIn("_plus3", tag_custom)

    def test_all_non_custom_presets_have_installed_models(self):
        discovered = wf.discover_onnx_models(q.AI_ONNX_DIR)
        for preset in wf.WORKFLOW_PRESETS:
            if preset.id == "custom":
                continue
            self.assertTrue(
                all(stage in discovered for stage in preset.stages),
                f"Preset {preset.id} missing stage models: {preset.stages}",
            )


class MultiStageInferenceAndPinningTests(unittest.TestCase):
    def test_multistage_chain_in_ram_preserves_rgb_channels_and_fp16(self):
        img = np.zeros((48, 64, 3), dtype=np.uint8)
        img[:, :32, 2] = 255  # BGR red
        img[:, 32:, 0] = 255  # BGR blue

        chain = "BroadcastToStudiox1+AniSD_AC_SPANx2+Ani4Kv2_Compactx2"
        engine = q.AI_upscale(
            selected_AI_model=chain,
            selected_gpu="0",
            input_resize_factor=1.0,
            tiles_resolution=512,
            vram_gb=4,
        )
        out = engine.AI_orchestration(img)
        self.assertEqual(out.shape, (48 * 4, 64 * 4, 3))
        self.assertEqual(out.dtype, np.uint8)
        left_patch = out[20:-20, 20:100]
        right_patch = out[20:-20, 156:-20]
        self.assertGreater(float(np.mean(left_patch[:, :, 2])), float(np.mean(left_patch[:, :, 0])) + 120.0)
        self.assertGreater(float(np.mean(right_patch[:, :, 0])), float(np.mean(right_patch[:, :, 2])) + 120.0)

    def test_cugan_fp16_handles_odd_non_mod16_dimensions(self):
        img = np.full((49, 65, 3), 120, dtype=np.uint8)
        engine = q.AI_upscale(
            selected_AI_model="Fallin_CUGAN_Softx2+Ani4Kv2_Compactx2",
            selected_gpu="0",
            input_resize_factor=1.0,
            tiles_resolution=512,
            vram_gb=4,
        )
        out = engine.AI_orchestration(img)
        self.assertEqual(out.shape, (49 * 4, 65 * 4, 3))
        self.assertEqual(out.dtype, np.uint8)

    def test_pin_video_shape_resolves_swapped_anime_axis_names(self):
        # Ani4Kv2_Compactx2 declares ['batch_size', 3, 'width', 'height']!
        model_path = os.path.join(q.AI_ONNX_DIR, "Ani4Kv2_Compactx2_fp32.onnx")
        overrides = q._resolve_pinned_dim_overrides(model_path, padded_h=48, padded_w=64)
        self.assertEqual(overrides["width"], 48)   # axis 2 (H)
        self.assertEqual(overrides["height"], 64)  # axis 3 (W)

        engine = q.AI_upscale(
            selected_AI_model="Ani4Kv2_Compactx2",
            selected_gpu="0",
            input_resize_factor=1.0,
            tiles_resolution=512,
            pin_video_shape=True,
        )
        img = np.zeros((48, 64, 3), dtype=np.uint8)
        out = engine.AI_orchestration(img)
        self.assertEqual(out.shape, (96, 128, 3))

    def test_16bit_output_depth_conversion(self):
        img16 = np.full((4, 4, 3), 65535, dtype=np.uint16)
        self.assertEqual(q.convert_to_output_depth(img16, ".png").dtype, np.uint16)
        self.assertEqual(q.convert_to_output_depth(img16, ".tiff").dtype, np.uint16)
        jpg8 = q.convert_to_output_depth(img16, ".jpg")
        self.assertEqual(jpg8.dtype, np.uint8)
        self.assertEqual(int(jpg8[0, 0, 0]), 255)
        bmp8 = q.convert_to_output_depth(img16, ".bmp")
        self.assertEqual(bmp8.dtype, np.uint8)


class PipelineEncodingAndSubtitlesTests(unittest.TestCase):
    def test_process_in_order_preserves_order_and_propagates_errors(self):
        items = list(range(12))
        results = list(process_in_order(
            stages=[[lambda x: x * 2, lambda x: x * 2], [lambda x: x + 1]],
            items=items,
            max_in_flight=4,
            should_stop=lambda: False,
        ))
        self.assertEqual(results, [x * 2 + 1 for x in items])

        def boom(x):
            if x == 3:
                raise RuntimeError("worker crash")
            return x

        with self.assertRaises(RuntimeError) as ctx:
            list(process_in_order([[boom]], [1, 2, 3, 4], max_in_flight=2, should_stop=lambda: False))
        self.assertIn("worker crash", str(ctx.exception))

    def test_preserve_sar_pixels_scales_up_short_side_for_352x240_4_3(self):
        self.assertEqual(
            q.get_target_ratio_dimensions(352, 240, "4:3", 10 / 11, preserve_sar_pixels=True),
            (352, 264),
        )
        self.assertEqual(
            q.get_target_ratio_dimensions(352, 240, "Auto", 10 / 11, preserve_sar_pixels=True),
            (352, 264),
        )
        self.assertEqual(
            q.get_target_ratio_dimensions(720, 480, "Auto", 8 / 9),
            (640, 480),
        )

    def test_subtitle_arguments_and_hvc1_tag(self):
        streams = [("2", "mov_text"), ("3", "hdmv_pgs_subtitle")]
        mkv_args = q.get_subtitle_arguments(streams, "out.mkv")
        self.assertEqual(mkv_args, ["-map", "1:2", "-map", "1:3", "-c:s:0", "srt", "-c:s:1", "copy"])
        mp4_args = q.get_subtitle_arguments(streams, "out.mp4")
        self.assertEqual(mp4_args, ["-map", "1:2", "-c:s", "mov_text"])
        self.assertEqual(q.build_container_tag_args("hevc_nvenc", ".mp4"), ["-tag:v", "hvc1"])
        self.assertEqual(q.build_container_tag_args("libx265", ".mov"), ["-tag:v", "hvc1"])
        self.assertEqual(q.build_container_tag_args("libx265", ".mkv"), [])
        self.assertEqual(q.build_container_tag_args("libx264", ".mp4"), [])

    def test_encoding_settings_preset_bt709_lanczos_and_dual_mono(self):
        s_x265 = q.encoding_settings_for_preset("x265", encode_quality="hq_10bit", audio_mode="left_mono", color_bt709=True)
        vf_x265 = q.build_video_scale_vf(2881, 2161, s_x265, "x265")
        self.assertIn("scale=2880:2160", vf_x265)
        self.assertIn("flags=lanczos", vf_x265)
        self.assertIn("in_color_matrix=bt601:out_color_matrix=bt709", vf_x265)
        self.assertIn("format=yuv420p10le", vf_x265)
        self.assertEqual(q.build_color_metadata_args(s_x265), ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"])
        self.assertIn("pan=stereo|c0=c0|c1=c0", q.build_audio_encoder_args(s_x265))

        s_nvenc = q.encoding_settings_for_preset("hevc_nvenc", encode_quality="hq_10bit", audio_mode="right_mono", color_bt709=True)
        self.assertIn("format=p010le", q.build_video_scale_vf(2880, 2160, s_nvenc, "hevc_nvenc"))
        self.assertIn("pan=stereo|c0=c1|c1=c1", q.build_audio_encoder_args(s_nvenc))
        # x264 fallback downgrades 10-bit pixel format to yuv420p cleanly
        self.assertIn("format=yuv420p", q.build_video_scale_vf(2880, 2160, s_nvenc, "x264"))

    def test_chunk_directory_initialized_on_task(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "ep01.mkv")
            with open(video_path, "wb") as f:
                f.write(b"0")
            task = q.VideoUpscaleTask(
                video_path=video_path,
                selected_output_path=tmpdir,
                selected_AI_model="AniSD_AC_SPANx2+AniSD_SPANx2",
                selected_AI_multithreading=1,
                selected_gpu="0",
                tiles_resolution=512,
                input_resize_factor=1.0,
                output_resize_factor=1.0,
                selected_sharpening_amount=0.0,
                selected_video_extension=".mkv",
                selected_encoding=q.EncodingSettings(encoder="x264"),
                selected_deinterlace="OFF",
                selected_workflow="anime_dvd_fast_4k",
            )
            self.assertTrue(task.chunks_directory.endswith("chunks"))


if __name__ == "__main__":
    unittest.main()
