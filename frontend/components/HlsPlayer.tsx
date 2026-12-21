'use client';

import Hls from 'hls.js';
import { useEffect, useRef, useState } from 'react';
import { useI18n } from './I18nProvider';

type HlsPlayerProps = {
  source: string;
  title: string;
  poster?: string | null;
  initialPositionSeconds?: number;
  onClose: () => void;
  onPlaybackEvent?: (event: PlayerEvent) => void;
};

export type PlayerEvent = {
  type: 'play' | 'pause' | 'ended' | 'heartbeat';
  currentTime: number;
  duration: number;
  paused: boolean;
  ended: boolean;
};

export default function HlsPlayer({
  source,
  title,
  poster,
  initialPositionSeconds = 0,
  onClose,
  onPlaybackEvent,
}: HlsPlayerProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const { t } = useI18n();
  const [message, setMessage] = useState('');

  useEffect(() => setMessage(t('loadingStream')), [t, source]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) {
      return;
    }
    const restorePosition = () => {
      if (initialPositionSeconds > 0 && Number.isFinite(video.duration)) {
        video.currentTime = Math.min(initialPositionSeconds, video.duration);
      }
    };
    video.addEventListener('loadedmetadata', restorePosition);
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) restorePosition();

    if (!source) {
      setMessage(t('noVideo'));
      return () => video.removeEventListener('loadedmetadata', restorePosition);
    }

    const isHls = new URL(source, window.location.href).pathname
      .toLowerCase()
      .endsWith('.m3u8');
    if (!isHls || video.canPlayType('application/vnd.apple.mpegurl')) {
      video.src = source;
      setMessage(isHls ? t('hlsReady') : t('videoReady'));
      return () => {
        video.removeEventListener('loadedmetadata', restorePosition);
        video.removeAttribute('src');
        video.load();
      };
    }

    if (!Hls.isSupported()) {
      setMessage(t('hlsUnsupported'));
      return () => video.removeEventListener('loadedmetadata', restorePosition);
    }

    const hls = new Hls({ enableWorker: true, lowLatencyMode: false });
    hls.loadSource(source);
    hls.attachMedia(video);
    hls.on(Hls.Events.MANIFEST_PARSED, () => setMessage(t('hlsReady')));
    hls.on(Hls.Events.ERROR, (_event, data) => {
      if (data.fatal) {
        setMessage(t('playbackError'));
      }
    });

    return () => {
      video.removeEventListener('loadedmetadata', restorePosition);
      hls.destroy();
    };
  }, [initialPositionSeconds, source, t]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !onPlaybackEvent) return;

    const report = (type: PlayerEvent['type']) => {
      onPlaybackEvent({
        type,
        currentTime: video.currentTime || 0,
        duration: Number.isFinite(video.duration) ? video.duration : 0,
        paused: video.paused,
        ended: video.ended,
      });
    };
    const onPlay = () => report('play');
    const onPause = () => report('pause');
    const onEnded = () => report('ended');
    const interval = window.setInterval(() => {
      if (!video.paused && !video.ended) report('heartbeat');
    }, 30_000);

    video.addEventListener('play', onPlay);
    video.addEventListener('pause', onPause);
    video.addEventListener('ended', onEnded);
    return () => {
      window.clearInterval(interval);
      video.removeEventListener('play', onPlay);
      video.removeEventListener('pause', onPause);
      video.removeEventListener('ended', onEnded);
    };
  }, [onPlaybackEvent]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  return (
    <div
      className="player-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="player-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="episode-player-title"
      >
        <div className="player-dialog-heading">
          <div>
            <p className="eyebrow">{t('episodePlayer')}</p>
            <h2 id="episode-player-title">{title}</h2>
          </div>
          <button
            type="button"
            className="player-close"
            onClick={onClose}
            aria-label={t('closePlayer')}
          >
            ×
          </button>
        </div>
        <div className="video-frame">
          <video
            ref={videoRef}
            controls
            controlsList="nodownload"
            disablePictureInPicture
            playsInline
            preload="metadata"
            poster={poster ?? undefined}
            aria-label={title}
            onContextMenu={(event) => event.preventDefault()}
          />
        </div>
        <p className="status" role="status">{message}</p>
      </section>
    </div>
  );
}
