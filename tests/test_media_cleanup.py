"""Limpeza de arquivos em falhas simuladas, sem rede nem ffmpeg."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from toolhub.errors import UserError
from toolhub.services import video_service as video
from toolhub.services import youtube_service as youtube


class MediaCleanupTests(unittest.TestCase):
    def test_video_failure_removes_partial_and_input(self):
        for error in (UserError('Falha de conversão'), RuntimeError('Falha inesperada')):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as folder:
                source = Path(folder) / 'input.mp4'
                source.write_bytes(b'input')
                other = Path(folder) / 'other.mp4'
                other.write_bytes(b'keep')

                def fail(cmd, *args):
                    Path(cmd[-1]).write_bytes(b'partial')
                    raise error

                with patch.object(video, 'DOWNLOAD_DIR', folder), patch.object(video, 'probe_duration', return_value=None), patch.object(video, 'update_job'), patch.object(video, 'run_ffmpeg', side_effect=fail):
                    with self.assertRaises(type(error)) as raised:
                        video.work_video_convert('test', str(source), 'result', 'mp4')
                    self.assertIs(raised.exception, error)
                self.assertEqual(list(Path(folder).iterdir()), [other])

    def test_video_success_keeps_result(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'input.mp4'
            source.write_bytes(b'input')

            def succeed(cmd, *args):
                Path(cmd[-1]).write_bytes(b'output')

            with patch.object(video, 'DOWNLOAD_DIR', folder), patch.object(video, 'probe_duration', return_value=None), patch.object(video, 'update_job'), patch.object(video, 'run_ffmpeg', side_effect=succeed):
                result = video.work_video_convert('test', str(source), 'result', 'mp4')
            self.assertFalse(source.exists())
            self.assertEqual((Path(folder) / result['filename']).read_bytes(), b'output')

    def test_youtube_failures_remove_only_own_files(self):
        import yt_dlp
        for fmt in ('mp4', 'mp3'):
            for stage in ('extract', 'exit', 'metadata'):
                with self.subTest(fmt=fmt, stage=stage), tempfile.TemporaryDirectory() as folder:
                    other = Path(folder) / 'yt_other_video.mp4'
                    other.write_bytes(b'keep')
                    error = RuntimeError('Falha simulada')

                    class Downloader:
                        def __init__(self, opts):
                            base = opts['outtmpl'].split('%(title)')[0]
                            self.output = base + 'video.' + fmt
                            for suffix in ('.part', '.ytdl', '.f137.mp4', '.f140.m4a', '.temp.mp4', '.' + fmt):
                                Path(base + 'video' + suffix).write_bytes(b'partial')

                        def __enter__(self):
                            return self

                        def __exit__(self, *args):
                            if stage == 'exit':
                                raise error

                        def extract_info(self, *args, **kwargs):
                            if stage == 'extract':
                                raise error
                            if stage == 'metadata':
                                Path(self.output).unlink()
                            return {'title': 'video', 'requested_downloads': [{'filepath': self.output}]}

                    with patch.object(youtube, 'DOWNLOAD_DIR', folder), patch.object(youtube, 'update_job'), patch.object(yt_dlp, 'YoutubeDL', Downloader):
                        with self.assertRaises((RuntimeError, FileNotFoundError)):
                            youtube.work_youtube('test', 'https://example.invalid', fmt)
                    self.assertEqual(list(Path(folder).iterdir()), [other])

    def test_youtube_success_keeps_result(self):
        import yt_dlp
        for fmt in ('mp4', 'mp3'):
            with self.subTest(fmt=fmt), tempfile.TemporaryDirectory() as folder:
                class Downloader:
                    def __init__(self, opts):
                        self.output = opts['outtmpl'].replace('%(title).60s', 'video').replace('%(ext)s', fmt)

                    def __enter__(self):
                        return self

                    def __exit__(self, *args):
                        pass

                    def extract_info(self, *args, **kwargs):
                        Path(self.output).write_bytes(b'output')
                        return {'title': 'video', 'requested_downloads': [{'filepath': self.output}]}

                with patch.object(youtube, 'DOWNLOAD_DIR', folder), patch.object(youtube, 'update_job'), patch.object(yt_dlp, 'YoutubeDL', Downloader):
                    result = youtube.work_youtube('test', 'https://example.invalid', fmt)
                self.assertEqual((Path(folder) / result['filename']).read_bytes(), b'output')


if __name__ == '__main__':
    unittest.main()
