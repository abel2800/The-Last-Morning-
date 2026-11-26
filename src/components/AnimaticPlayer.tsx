import React, { useEffect, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  VolumeX,
} from 'lucide-react';
import { ACTS, SCENES, SceneItem } from '../data/storyboard';

interface AnimaticPlayerProps {
  onSelectScene: (scene: SceneItem) => void;
  externalPlaySignal: number;
}

export const AnimaticPlayer: React.FC<AnimaticPlayerProps> = ({
  onSelectScene,
  externalPlaySignal,
}) => {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [sceneElapsed, setSceneElapsed] = useState(0);
  const [sceneNotesEnabled, setSceneNotesEnabled] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [failedImages, setFailedImages] = useState<Record<number, boolean>>({});
  const containerRef = useRef<HTMLDivElement>(null);

  const currentScene = SCENES[currentIndex];
  const currentAct = ACTS.find((a) => a.number === currentScene.actNumber) || ACTS[0];

  const totalDuration = SCENES.reduce((acc, s) => acc + s.durationSec, 0);
  const elapsedBeforeCurrent = SCENES.slice(0, currentIndex).reduce(
    (acc, s) => acc + s.durationSec,
    0
  );
  const totalElapsed = elapsedBeforeCurrent + sceneElapsed;

  // Trigger playback when user clicks top bar CTA
  useEffect(() => {
    if (externalPlaySignal > 0) {
      setCurrentIndex(0);
      setSceneElapsed(0);
      setIsPlaying(true);
    }
  }, [externalPlaySignal]);

  // Playback timer
  useEffect(() => {
    if (!isPlaying) return;

    const interval = window.setInterval(() => {
      setSceneElapsed((prev) => {
        const next = prev + 0.1;
        if (next >= currentScene.durationSec) {
          if (currentIndex < SCENES.length - 1) {
            setCurrentIndex((idx) => idx + 1);
            return 0;
          } else {
            setIsPlaying(false);
            return currentScene.durationSec;
          }
        }
        return next;
      });
    }, 100);

    return () => window.clearInterval(interval);
  }, [isPlaying, currentIndex, currentScene.durationSec]);

  const handleTogglePlay = () => {
    if (!isPlaying && currentIndex === SCENES.length - 1 && sceneElapsed >= currentScene.durationSec) {
      setCurrentIndex(0);
      setSceneElapsed(0);
    }
    setIsPlaying((p) => !p);
  };

  const handleRestart = () => {
    setCurrentIndex(0);
    setSceneElapsed(0);
    setIsPlaying(true);
  };

  const handleJump = (index: number) => {
    const clamped = Math.max(0, Math.min(SCENES.length - 1, index));
    setCurrentIndex(clamped);
    setSceneElapsed(0);
  };

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    try {
      if (!document.fullscreenElement) {
        await containerRef.current.requestFullscreen();
        setIsFullscreen(true);
      } else {
        await document.exitFullscreen();
        setIsFullscreen(false);
      }
    } catch {
      // Ignore fullscreen denial in restricted iframes
    }
  };

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const formatTime = (sec: number) => {
    const rounded = Math.floor(sec);
    const m = Math.floor(rounded / 60);
    const s = rounded % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const hasValidImage = Boolean(currentScene.imagePath) && !failedImages[currentScene.id];

  return (
    <div
      ref={containerRef}
      className={`bg-[#141412] border border-[#272622] rounded-xl overflow-hidden ${
        isFullscreen ? 'flex flex-col justify-between h-screen rounded-none border-0' : ''
      }`}
    >
      <div className="relative aspect-video w-full bg-[#090908] overflow-hidden">
        {hasValidImage ? (
          <img
            key={currentScene.id}
            src={currentScene.imagePath}
            alt={`Scene ${currentScene.code}: ${currentScene.title}`}
            referrerPolicy="no-referrer"
            onError={() =>
              setFailedImages((prev) => ({ ...prev, [currentScene.id]: true }))
            }
            className="w-full h-full object-cover transition-opacity duration-700"
          />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-[#191815] via-[#10100E] to-[#0B0B0A] p-8 text-center">
            <span className="font-mono text-xs tracking-widest text-[#E6B325] mb-2">
              SCENE {currentScene.code}
            </span>
            <p className="font-serif text-2xl text-[#F4F1EA]">{currentScene.title}</p>
            <p className="text-sm text-[#9C978B] max-w-md mt-2">{currentScene.summary}</p>
          </div>
        )}

        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-black/30" />

        <div className="absolute top-4 left-5 right-5 flex items-center justify-between text-xs text-[#F4F1EA]/90">
          <div className="flex items-center gap-2 font-mono tabular-nums bg-black/55 backdrop-blur-sm px-3 py-1.5 rounded-md border border-white/10">
            <span className="text-[#E6B325]">SCENE {currentScene.code}/24</span>
            <span aria-hidden="true" className="text-white/40">·</span>
            <span>{currentScene.title}</span>
          </div>
          <div className="hidden sm:flex items-center gap-2 font-mono tabular-nums bg-black/55 backdrop-blur-sm px-3 py-1.5 rounded-md border border-white/10 text-[#D8D3C8]">
            <span>{currentAct.title.split('—')[0].trim()}</span>
            <span aria-hidden="true" className="text-white/40">·</span>
            <span>{currentScene.camera}</span>
          </div>
        </div>

        {currentScene.titleCard && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="bg-black/50 backdrop-blur-[2px] px-6 py-2.5 border-y border-[#E6B325]/40">
              <span className="font-serif text-xl sm:text-2xl tracking-[0.22em] text-[#F4F1EA]">
                {currentScene.titleCard}
              </span>
            </div>
          </div>
        )}

        {!isPlaying && (
          <button
            type="button"
            onClick={handleTogglePlay}
            aria-label="Play 95-second static storyboard preview"
            className="absolute inset-0 m-auto w-16 h-16 rounded-full bg-[#E6B325] text-[#0B0B0A] flex items-center justify-center shadow-lg hover:scale-105 transition-transform focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#E6B325] cursor-pointer"
          >
            <Play className="w-7 h-7 fill-current ml-0.5" />
          </button>
        )}

      </div>

      <div className="px-4 sm:px-6 pt-4 pb-3 border-t border-[#272622]">
        {sceneNotesEnabled && (
          <p className="mb-3 text-center text-xs leading-relaxed text-[#D8D3C8]">
            <span className="mr-2 font-semibold text-[#E6B325]">SCENE NOTE</span>
            {currentScene.summary}
          </p>
        )}
        <div
          className="grid gap-1 mb-3"
          style={{ gridTemplateColumns: `repeat(${SCENES.length}, minmax(0, 1fr))` }}
          role="group"
          aria-label="Scene timeline scrubber"
        >
          {SCENES.map((scene, idx) => {
            const isActive = idx === currentIndex;
            const isPast = idx < currentIndex;
            return (
              <button
                key={scene.id}
                type="button"
                onClick={() => handleJump(idx)}
                title={`Scene ${scene.code}: ${scene.title} (${scene.durationSec}s)`}
                aria-label={`Jump to Scene ${scene.code}: ${scene.title}`}
                className="group relative h-6 flex items-center cursor-pointer focus-visible:outline-2 focus-visible:outline-[#E6B325]"
              >
                <span
                  className={`block w-full h-1.5 rounded-sm transition-colors ${
                    isActive
                      ? 'bg-[#E6B325]'
                      : isPast
                        ? 'bg-[#E6B325]/45 group-hover:bg-[#E6B325]/70'
                        : 'bg-[#2B2924] group-hover:bg-[#49453C]'
                  }`}
                />
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleTogglePlay}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-[#E6B325] text-[#0B0B0A] text-xs font-semibold hover:bg-[#F0C13B] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5 fill-current" />}
              <span>{isPlaying ? 'Pause' : 'Play Film'}</span>
            </button>

            <button
              type="button"
              onClick={() => handleJump(currentIndex - 1)}
              disabled={currentIndex === 0}
              aria-label="Previous scene"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] hover:border-[#3D3A33] disabled:opacity-35 transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => handleJump(currentIndex + 1)}
              disabled={currentIndex === SCENES.length - 1}
              aria-label="Next scene"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] hover:border-[#3D3A33] disabled:opacity-35 transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              <ChevronRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={handleRestart}
              aria-label="Restart film"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] hover:border-[#3D3A33] transition-colors cursor-pointer"
            >
              <RotateCcw className="w-4 h-4" />
            </button>

            <span className="ml-2 font-mono text-xs tabular-nums text-[#9C978B]">
              {formatTime(totalElapsed)} / {formatTime(totalDuration)}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setSceneNotesEnabled((s) => !s)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                sceneNotesEnabled
                  ? 'border-[#E6B325]/50 text-[#E6B325] bg-[#E6B325]/10'
                  : 'border-[#272622] text-[#9C978B] hover:text-[#F4F1EA]'
              }`}
            >
              Scene notes {sceneNotesEnabled ? 'On' : 'Off'}
            </button>

            <button
              type="button"
              disabled
              title="The storyboard animatic has no Addis audio. Amharic narration is only played when included in a rendered video."
              aria-label="Amharic voice-over is not attached to this storyboard animatic"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium border border-[#272622] text-[#77736B] whitespace-nowrap shrink-0 cursor-not-allowed"
            >
              <VolumeX className="w-3.5 h-3.5" />
              <span>Amharic voice-over pending</span>
            </button>

            <button
              type="button"
              onClick={() => onSelectScene(currentScene)}
              className="px-3 py-1.5 rounded-md text-xs font-medium border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] hover:border-[#3D3A33] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Inspect Frame
            </button>

            <button
              type="button"
              onClick={toggleFullscreen}
              aria-label={isFullscreen ? 'Exit fullscreen' : 'Fullscreen player'}
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] hover:border-[#3D3A33] transition-colors cursor-pointer"
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
