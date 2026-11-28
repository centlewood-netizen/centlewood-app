import shutil
import subprocess
import tempfile
from pathlib import Path

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from .models import Film


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def transcode_film_to_hls(self, film_id):
    film = Film.objects.get(pk=film_id)

    with tempfile.TemporaryDirectory(prefix='centlewood-hls-') as temp_dir:
        work_dir = Path(temp_dir)
        source_path = work_dir / 'source-video'
        output_dir = work_dir / 'hls'
        output_dir.mkdir()

        with film.video_file.open('rb') as source, source_path.open('wb') as destination:
            shutil.copyfileobj(source, destination)

        playlist_path = output_dir / 'index.m3u8'
        segment_pattern = output_dir / 'segment_%05d.ts'
        command = [
            'ffmpeg', '-nostdin', '-y', '-i', str(source_path),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
            '-c:a', 'aac', '-b:a', '128k', '-ac', '2',
            '-hls_time', '6', '-hls_playlist_type', 'vod',
            '-hls_flags', 'independent_segments',
            '-hls_segment_filename', str(segment_pattern), str(playlist_path),
        ]

        try:
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=21600)
        except (OSError, subprocess.SubprocessError) as error:
            raise self.retry(exc=error)

        stored_paths = []
        for path in sorted(output_dir.iterdir()):
            destination = f'films/hls/{film.pk}/{path.name}'
            with path.open('rb') as stream:
                stored_paths.append(default_storage.save(destination, ContentFile(stream.read())))

    return {'film_id': film.pk, 'playlist': stored_paths[0], 'files': len(stored_paths)}
