"""GUI layout regression: no label may clip or be overpainted on UPSCALE or CONVERT tabs."""

import time
import unittest

import QualityScaler as q


class GuiLayoutTests(unittest.TestCase):

    def setUp(self):
        self.old_state = q.app_state
        self.root = q.CTk()
        self.root.geometry("1000x675+10000+10000")
        self.root.resizable(False, False)
        q.apply_app_zoom(1.0)
        for size in (8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24):
            setattr(q, f"bold{size}", q.CTkFont(family=q.platform_services.ui_font_family(),
                                                size=size, weight="bold"))
        for name in ("clear_icon", "logo_git", "logo_telegram", "log_icon",
                     "stop_icon", "upscale_icon", "info_icon"):
            setattr(q, name, None)

        prefs = q.UserPreferences()
        state = q.AppState(prefs)
        state.window = self.root
        state.info_message = q.StringVar(master=self.root, value="Ready")
        state.selected_output_path = q.StringVar(master=self.root, value=q.OUTPUT_PATH_CODED)
        state.selected_input_resize_factor = q.StringVar(master=self.root, value="50")
        state.selected_output_resize_factor = q.StringVar(master=self.root, value="100")
        state.selected_VRAM_limiter = q.StringVar(master=self.root, value="6")
        state.selected_video_codec = q.StringVar(master=self.root, value=prefs.video_codec)
        state.selected_quality_value = q.StringVar(master=self.root, value=prefs.codec_quality_value)
        state.selected_keyframe_interval = q.StringVar(master=self.root, value=prefs.keyframe_interval)
        state.selected_audio_bitrate = q.StringVar(master=self.root, value=prefs.audio_bitrate)
        state.selected_extra_args = q.StringVar(master=self.root, value=prefs.extra_args)
        state.convert_encoder_info = q.StringVar(master=self.root, value="")
        state.convert_container_info = q.StringVar(master=self.root, value="")
        state.selected_workflow_var = q.StringVar(master=self.root, value=prefs.workflow)
        state.selected_ai_model_var = q.StringVar(master=self.root, value=prefs.ai_model)
        state.selected_stage2_var = q.StringVar(master=self.root, value=prefs.stage2_model)
        state.selected_sharpening_var = q.StringVar(master=self.root, value=prefs.sharpening)
        state.selected_deinterlace_var = q.StringVar(master=self.root, value=prefs.deinterlace)
        state.selected_pre_clean_var = q.StringVar(master=self.root, value=prefs.pre_clean)
        state.selected_target_res_var = q.StringVar(master=self.root, value=prefs.target_resolution)
        state.selected_target_ratio_var = q.StringVar(master=self.root, value=prefs.target_ratio)
        state.selected_keep_frames_var = q.StringVar(master=self.root, value="ON" if prefs.keep_frames else "OFF")
        state.selected_pipeline_var = q.StringVar(master=self.root, value=prefs.video_pipeline)
        state.selected_sar_mode_var = q.StringVar(master=self.root, value="Standard")
        state.selected_quality_mode_var = q.StringVar(master=self.root, value=prefs.codec_quality_mode)
        state.selected_preset_var = q.StringVar(master=self.root, value=prefs.codec_preset)
        state.selected_tune_var = q.StringVar(master=self.root, value=prefs.codec_tune)
        state.selected_pixel_format_var = q.StringVar(master=self.root, value=prefs.pixel_format)
        state.selected_scale_filter_var = q.StringVar(master=self.root, value=prefs.scale_filter)
        state.selected_color_matrix_var = q.StringVar(master=self.root, value=prefs.color_matrix)
        state.selected_audio_codec_var = q.StringVar(master=self.root, value=prefs.audio_codec)
        state.selected_audio_channels_var = q.StringVar(master=self.root, value=prefs.audio_channels)
        state.selected_subtitles_var = q.StringVar(master=self.root, value="Copy")
        state.selected_faststart_var = q.StringVar(master=self.root, value="ON")
        state.ui_jobs = q.BackgroundJobs()
        q.app_state = state

        q.GPU.detected = [q.GPU(name="RTX 4090 Laptop GPU", vram_gb=16.0,
                                device_id=0, vendor_id=q.GPU.VENDOR_NVIDIA)]
        state.preferences.gpu = q.GPU.default()

        q.App._load_widgets = None
        q.App._action_button = None
        q.App._test_button = None
        self.app = q.App(self.root)
        self.pump()

    def tearDown(self):
        q.cancel_tk_callbacks(self.root)
        self.root.destroy()
        q.app_state = self.old_state

    def pump(self, duration=0.25):
        end = time.monotonic() + duration
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def text_widgets(self):
        found = []

        def walk(widget):
            for child in widget.winfo_children():
                try:
                    mapped = child.winfo_ismapped()
                except Exception:
                    mapped = False
                if mapped:
                    try:
                        text = child.cget("text")
                    except Exception:
                        text = None
                    if (isinstance(text, str) and text.strip() and text != "----"
                            and child.winfo_width() > 1 and child.winfo_height() > 1):
                        try:
                            scale = child._apply_widget_scaling(1)
                            needed = max(child._font.measure(line) for line in text.split("\n")) * scale
                        except Exception:
                            needed = None
                        found.append((child, text, needed))
                walk(child)

        walk(self.root)
        return found

    def assert_tab_layout_clean(self):
        entries = self.text_widgets()
        clipped = []
        overpainted = []
        for widget, text, needed in entries:
            if needed is None:
                continue
            if needed > widget.winfo_width() + 1:
                clipped.append(f"{text!r} needs {needed:.0f}px, has {widget.winfo_width()}px")
            if "\n" in text:
                continue
            x, y, height = widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_height()
            for other, other_text, _ in entries:
                if other is widget or str(other).startswith(str(widget)) or str(widget).startswith(str(other)):
                    continue
                if "\n" in other_text:
                    continue
                other_x, other_y, other_height = other.winfo_rootx(), other.winfo_rooty(), other.winfo_height()
                if other_x <= x:
                    continue
                if min(y + height, other_y + other_height) - max(y, other_y) <= 2:
                    continue
                if other_x < x + needed:
                    overpainted.append(f"{text!r} reaches into {other_text!r}")
        self.assertEqual(clipped, [])
        self.assertEqual(overpainted, [])

    def test_upscale_tab_has_no_clipped_or_overlapping_labels(self):
        q.App.show_tab(q.App.TAB_UPSCALE)
        self.pump()
        self.assert_tab_layout_clean()

    def test_convert_tab_has_no_clipped_or_overlapping_labels(self):
        q.App.show_tab(q.App.TAB_CONVERT)
        self.pump()
        self.assert_tab_layout_clean()

    def test_widest_gpu_name_fits_its_menu(self):
        menu_width = q.App.menu_width_for_texts(q.GPU.menu_list(), q.little_menu_width, 150)
        self.assertGreaterEqual(menu_width, q.bold11.measure("RTX 4090 Laptop GPU"))
        left_start = q.COL_INFO_L * q.APP_DESIGN_WIDTH - q.ROW_INFO_MIN_WIDTH / 2 + q.ROW_LABEL_OFFSET
        left_value = left_start + q.bold13.measure("GPU") + q.ROW_GAP
        right_label_start = (q.APP_DESIGN_WIDTH - q.ROW_PANEL_RIGHT_MARGIN
                             - (q.little_textbox_width + 2) - q.ROW_GAP
                             - q.bold13.measure("GPU VRAM (GB)"))
        self.assertLessEqual(left_value + menu_width + 2, right_label_start)


if __name__ == "__main__":
    unittest.main()
