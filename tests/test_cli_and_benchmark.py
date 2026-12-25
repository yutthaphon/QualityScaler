import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import QualityScaler as q

ROOT = Path(__file__).resolve().parents[1]
CLI = str(ROOT / "qs_cli.py")


def _make_ikkyusan_spec_clip(output_path: str, duration: float = 1.2, max_frames: int | None = None) -> None:
    """Generate a synthetic 352x240 SAR 10:11 (4:3) MPEG-2 1048k interlaced 29.97i + MP2 48kHz clip."""
    cmd = [
        q.FFMPEG_EXE_PATH, "-y", "-nostdin", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc2=size=352x240:rate=30000/1001:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={duration}",
        "-vf", "setsar=10/11",
    ]
    if max_frames is not None:
        cmd.extend(["-frames:v", str(max_frames)])
    cmd.extend([
        "-c:v", "mpeg2video", "-b:v", "1048k", "-flags", "+ilme+ildct", "-pix_fmt", "yuv420p",
        "-c:a", "mp2", "-b:a", "128k", "-ac", "2", "-ar", "48000",
        output_path,
    ])
    subprocess.run(cmd, check=True)


class CliAndBenchmarkEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="qs-cli-test-")
        cls.work = cls._tmpdir.name
        cls.probe_clip = os.path.join(cls.work, "ikkyu_probe.mpg")
        cls.clip = os.path.join(cls.work, "ikkyu_sample.mpg")
        _make_ikkyusan_spec_clip(cls.probe_clip, duration=1.2)
        _make_ikkyusan_spec_clip(cls.clip, duration=0.2, max_frames=2)

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, CLI, *args],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=600,
            check=False,
        )

    def test_list_models_and_workflows_json(self):
        proc_m = self._run_cli("list-models", "--json")
        self.assertEqual(proc_m.returncode, 0, proc_m.stderr)
        data_m = json.loads(proc_m.stdout)
        self.assertGreaterEqual(data_m["count"], 18)

        proc_w = self._run_cli("list-workflows", "--json")
        self.assertEqual(proc_w.returncode, 0, proc_w.stderr)
        data_w = json.loads(proc_w.stdout)
        ids = {w["id"] for w in data_w["workflows"]}
        self.assertIn("cel_anime_4k", ids)
        self.assertIn("anime_dvd_fast_4k", ids)
        self.assertIn("anime_cugan_clean_4k", ids)
        self.assertIn("anime_6b_4k", ids)
        for row in data_w["workflows"]:
            self.assertTrue(row["all_models_installed"], f"Not all models installed for {row['id']}")

    def test_probe_detects_4_3_sar_preserved_and_4k_target(self):
        proc = self._run_cli("probe", self.probe_clip, "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["width"], 352)
        self.assertEqual(data["height"], 240)
        self.assertEqual(data["target_ratio"], "4:3")
        self.assertEqual(data["sar_preserved_size"], [352, 264])
        self.assertEqual(data["target_4k_size"], [2880, 2160])
        self.assertIn(data["recommended_deinterlace"], ("IVTC", "Bwdif", "OFF"))
        self.assertEqual(data["recommended_audio"], "aac_192k")

    def test_workflow_comparison_creates_reports_zoom_grids_and_4k_clips(self):
        out_dir = os.path.join(self.work, "wf_test")
        proc = self._run_cli(
            "test", self.clip,
            "--output", out_dir,
            "--workflows", "anime_dvd_fast_4k,anime_cugan_clean_4k",
            "--start", "0",
            "--duration", "0.2",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertIn(report["recommended_workflow"], ("anime_dvd_fast_4k", "anime_cugan_clean_4k"))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "test_report.json")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "test_report.md")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "comparison_zoom_01.png")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "comparison_overview_01.png")))
        for row in report["results"]:
            clip_path = row["sample_clip"]
            self.assertTrue(os.path.isfile(clip_path), f"Missing sample clip: {clip_path}")
            probe = subprocess.run(
                [q.FFPROBE_EXE_PATH, "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height", "-of", "csv=p=0", clip_path],
                capture_output=True, text=True, check=True,
            ).stdout.strip()
            self.assertEqual(probe, "2880,2160")

    def test_run_workflow_end_to_end_produces_2880x2160_bt709_aac(self):
        out_dir = os.path.join(self.work, "run_out")
        proc = self._run_cli(
            "run", self.clip,
            "--output", out_dir,
            "--workflow", "anime_dvd_fast_4k",
            "--deinterlace", "OFF",
            "--codec", "x264",
            "--ext", ".mkv",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertTrue(summary["ok"], summary)

        mkv_files = list(Path(out_dir).glob("*.mkv"))
        self.assertEqual(len(mkv_files), 1, f"Expected 1 mkv output, got {mkv_files}")
        probe = json.loads(subprocess.run(
            [q.FFPROBE_EXE_PATH, "-v", "error", "-show_streams", "-of", "json", str(mkv_files[0])],
            capture_output=True, text=True, check=True,
        ).stdout)
        vstream = next(s for s in probe["streams"] if s["codec_type"] == "video")
        astream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
        self.assertEqual((vstream["width"], vstream["height"]), (2880, 2160))
        self.assertEqual(vstream.get("color_space"), "bt709")
        self.assertEqual(astream["codec_name"], "aac")


if __name__ == "__main__":
    unittest.main()
