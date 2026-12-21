'use client';

import Hls from 'hls.js';
import { useEffect, useRef, useState } from 'react';
import type { Trailer } from './trailer-grid';
import { useI18n } from '../components/I18nProvider';

export default function HlsPlayer({ trailer, onClose }: { trailer: Trailer; onClose: () => void }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const { t } = useI18n();
  const [message, setMessage] = useState('');
  const source = trailer.hls_url || trailer.video_url;

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !source) return;
    setMessage(t('loadingStream'));

    if (!trailer.hls_url) {
      video.src = source;
      setMessage(t('videoReady'));
      return () => {
        video.removeAttribute('src');
        video.load();
      };
    }

    if (video.canPlayType('application/vnd.apple.mpegurl')) {
      video.src = source;
      setMessage(t('hlsReady'));
      return () => {
        video.removeAttribute('src');
        video.load();
      };
    }

    if (!Hls.isSupported()) {
      setMessage(t('hlsUnsupported'));
      return;
    }

    const hls = new Hls({ enableWorker: true, lowLatencyMode: false });
    hls.loadSource(source);
    hls.attachMedia(video);
    hls.on(Hls.Events.MANIFEST_PARSED, () => setMessage(t('hlsReady')));
    hls.on(Hls.Events.ERROR, (_event, data) => {
      if (data.fatal) setMessage(t('playbackError'));
    });

    return () => hls.destroy();
  }, [source, trailer.hls_url, t]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  return (
    <div className="player-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className="player-dialog" role="dialog" aria-modal="true" aria-labelledby="player-title">
        <div className="player-dialog-heading">
          <div>
            <p className="eyebrow">{t('viewTrailer')}</p>
            <h2 id="player-title">{trailer.title}</h2>
          </div>
          <button type="button" className="player-close" onClick={onClose} aria-label={t('closePlayer')}>×</button>
        </div>
        <div className="video-frame">
          <video
            ref={videoRef}
            controls
            controlsList="nodownload"
            disablePictureInPicture
            playsInline
            preload="metadata"
            poster={trailer.thumbnail ?? undefined}
            aria-label={trailer.title}
            onContextMenu={(event) => event.preventDefault()}
          />
        </div>
        <p className="status" role="status">{message}</p>
      </section>
    </div>
  );
}
