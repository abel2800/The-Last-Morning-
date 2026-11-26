import React, { useEffect, useState } from 'react';
import { Check, ChevronLeft, ChevronRight, Copy, Download, X } from 'lucide-react';
import { ACTS, SceneItem } from '../data/storyboard';

interface SceneModalProps {
  scene: SceneItem | null;
  onClose: () => void;
  onNavigate: (sceneId: number) => void;
}

export const SceneModal: React.FC<SceneModalProps> = ({ scene, onClose, onNavigate }) => {
  const [copied, setCopied] = useState(false);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
    setCopied(false);
  }, [scene?.id]);

  useEffect(() => {
    if (!scene) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowLeft' && scene.id > 1) onNavigate(scene.id - 1);
      if (e.key === 'ArrowRight' && scene.id < 24) onNavigate(scene.id + 1);
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [scene, onClose, onNavigate]);

  if (!scene) return null;

  const act = ACTS.find((a) => a.number === scene.actNumber);

  const handleCopyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(scene.prompt);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard fallback ignored
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4 sm:p-6 overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-labelledby="scene-modal-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-5xl bg-[#141412] border border-[#272622] rounded-xl overflow-hidden shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#272622]">
          <div className="flex items-center gap-3 text-xs text-[#9C978B] font-mono tabular-nums">
            <span className="text-[#E6B325] font-medium">SCENE {scene.code} / 24</span>
            <span aria-hidden="true">·</span>
            <span>{scene.timecodeStart}</span>
            <span aria-hidden="true">·</span>
            <span>{scene.durationSec}s</span>
            <span aria-hidden="true" className="hidden sm:inline">·</span>
            <span className="hidden sm:inline">{scene.characterStage}</span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onNavigate(scene.id - 1)}
              disabled={scene.id <= 1}
              aria-label="Previous scene"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] disabled:opacity-35 cursor-pointer disabled:cursor-not-allowed"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => onNavigate(scene.id + 1)}
              disabled={scene.id >= 24}
              aria-label="Next scene"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] disabled:opacity-35 cursor-pointer disabled:cursor-not-allowed"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close scene inspector"
              className="p-2 rounded-md border border-[#272622] text-[#D8D3C8] hover:text-[#F4F1EA] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="aspect-video w-full bg-[#090908]">
          {scene.imagePath && !imgError ? (
            <img
              src={scene.imagePath}
              alt={`Scene ${scene.code}: ${scene.title}`}
              referrerPolicy="no-referrer"
              onError={() => setImgError(true)}
              className="w-full h-full object-cover"
            />
          ) : (
            <div className="w-full h-full flex flex-col items-center justify-center p-8 text-center">
              <span className="font-mono text-xs text-[#E6B325] mb-2">SCENE {scene.code}</span>
              <p className="font-serif text-2xl text-[#F4F1EA]">{scene.title}</p>
            </div>
          )}
        </div>

        <div className="p-5 sm:p-7 grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 space-y-3">
            <div className="text-xs text-[#9C978B]">
              {act?.title} <span aria-hidden="true">·</span> {scene.emotion}
            </div>
            <h3 id="scene-modal-title" className="font-serif text-2xl sm:text-3xl text-[#F4F1EA]">
              {scene.title}
            </h3>
            <p className="text-sm leading-relaxed text-[#D8D3C8]">{scene.summary}</p>
            {act && (
              <p className="text-xs italic text-[#9C978B] pt-2 border-t border-[#272622]">
                Narration: “{act.narration}”
              </p>
            )}
          </div>

          <div className="lg:col-span-5 flex flex-col justify-between gap-4 border-t lg:border-t-0 lg:border-l border-[#272622] pt-4 lg:pt-0 lg:pl-6">
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-[#9C978B]">
                <span>Camera</span>
                <span className="text-[#F4F1EA]">{scene.camera}</span>
              </div>
              <div className="flex items-center justify-between text-xs text-[#9C978B]">
                <span>Character Stage</span>
                <span className="text-[#F4F1EA]">{scene.characterStage}</span>
              </div>
              <div className="pt-2">
                <p className="text-xs text-[#9C978B] mb-1.5">Production Direction Prompt</p>
                <p className="text-xs leading-relaxed text-[#D8D3C8] bg-[#0B0B0A] border border-[#272622] rounded-lg p-3">
                  {scene.prompt}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 pt-2">
              <button
                type="button"
                onClick={handleCopyPrompt}
                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2 rounded-md border border-[#272622] text-xs font-medium text-[#F4F1EA] hover:border-[#3D3A33] transition-colors whitespace-nowrap cursor-pointer"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-[#E6B325]" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? 'Copied Prompt' : 'Copy Prompt'}</span>
              </button>

              {scene.imagePath && (
                <a
                  href={scene.imagePath}
                  download={`scene_${scene.code}_${scene.title.toLowerCase().replace(/[^a-z0-9]+/g, '_')}.jpg`}
                  className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2 rounded-md bg-[#E6B325] text-[#0B0B0A] text-xs font-semibold hover:bg-[#F0C13B] transition-colors whitespace-nowrap"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download Frame</span>
                </a>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
