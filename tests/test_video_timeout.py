"""Execute: python -m unittest discover -s tests -p test_video_timeout.py -v"""
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from toolhub.errors import UserError
from toolhub.services import video_service as video


class VideoTimeoutTests(unittest.TestCase):
    def run_script(self, script, limit):
        real_popen = subprocess.Popen
        processes = []

        def start(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            processes.append(proc)
            return proc

        with tempfile.TemporaryFile() as errors, \
                patch.object(video, 'CONVERT_TIMEOUT_SECONDS', limit), \
                patch.object(video, 'update_job') as updates, \
                patch.object(video.subprocess, 'Popen', side_effect=start):
            try:
                video.run_ffmpeg([sys.executable, '-u', '-c', script], errors, 10, 'test')
            finally:
                for proc in processes:
                    self.assertIsNotNone(proc.poll())
                    self.assertTrue(proc.stdout.closed)
        return updates

    def test_silent_process_is_killed(self):
        started = time.monotonic()
        with self.assertRaisesRegex(UserError, 'A conversão demorou demais e foi cancelada'):
            self.run_script('import time; time.sleep(60)', 0.3)
        self.assertLess(time.monotonic() - started, 10)

    def test_closed_stdout_does_not_bypass_timeout(self):
        with self.assertRaisesRegex(UserError, 'demorou demais'):
            self.run_script('import os,time; os.close(1); time.sleep(60)', 0.3)

    def test_progress_and_success(self):
        updates = self.run_script("print('out_time_us=5000000'); print('speed=2x')", 10)
        updates.assert_any_call('test', progress=50)
        updates.assert_any_call('test', detail='velocidade 2x')

    def test_failure_keeps_friendly_error(self):
        with self.assertRaisesRegex(UserError, 'Não foi possível converter'):
            self.run_script('import sys; sys.exit(1)', 10)

    def test_timeout_removes_input_and_partial_output(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'input.mp4'
            source.write_bytes(b'input')

            def timeout(cmd, *args):
                Path(cmd[-1]).write_bytes(b'partial')
                raise UserError('A conversão demorou demais e foi cancelada.')

            with patch.object(video, 'DOWNLOAD_DIR', folder), \
                    patch.object(video, 'probe_duration', return_value=None), \
                    patch.object(video, 'update_job'), \
                    patch.object(video, 'run_ffmpeg', side_effect=timeout):
                with self.assertRaisesRegex(UserError, 'demorou demais'):
                    video.work_video_convert('test', str(source), 'result', 'mp4')
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
