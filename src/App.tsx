import React, { useEffect, useMemo, useState } from 'react';
import { Download, Play } from 'lucide-react';
import { AnimaticPlayer } from './components/AnimaticPlayer';
import { ReferenceGallery } from './components/ReferenceGallery';
import { SceneModal } from './components/SceneModal';
import { ACTS, FILM_META, SCENES, SceneItem } from './data/storyboard';

export default function App() {
  const [selectedAct, setSelectedAct] = useState<number | 'all'>('all');
  const [activeScene, setActiveScene] = useState<SceneItem | null>(null);
  const [playSignal, setPlaySignal] = useState(0);
  const [failedThumbs, setFailedThumbs] = useState<Record<number, boolean>>({});
  const [hasAmharicFilm, setHasAmharicFilm] = useState(false);

  useEffect(() => {
    let active = true;
    fetch('/videos/meskel-amharic.mp4', { method: 'HEAD' })
      .then((response) => {
        if (active) setHasAmharicFilm(response.ok);
      })
      .catch(() => {
        if (active) setHasAmharicFilm(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const filteredScenes = useMemo(() => {
    if (selectedAct === 'all') return SCENES;
    return SCENES.filter((s) => s.actNumber === selectedAct);
  }, [selectedAct]);

  const handleWatchFilm = () => {
    const el = document.getElementById('screening');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
    }
    setPlaySignal((n) => n + 1);
  };

  const handleNavigateModal = (sceneId: number) => {
    const found = SCENES.find((s) => s.id === sceneId);
    if (found) setActiveScene(found);
  };

  const handleExportProductionScript = () => {
    const lines: string[] = [
      `# ${FILM_META.title}`,
      `${FILM_META.runtime} · ${FILM_META.sceneCount} Scenes · ${FILM_META.aspectRatio} · ${FILM_META.setting}`,
      '',
      `Central Message: ${FILM_META.centralMessage}`,
      '',
    ];

    ACTS.forEach((act) => {
      lines.push(`## ${act.title} (${act.timeRange})`);
      lines.push(`Emotional Direction: ${act.emotionalDirection}`);
      lines.push(`Narration: "${act.narration}"`);
      lines.push('');

      SCENES.filter((s) => s.actNumber === act.number).forEach((scene) => {
        lines.push(`### Scene ${scene.code} — ${scene.title} (${scene.durationSec}s · ${scene.timecodeStart})`);
        lines.push(`Camera: ${scene.camera} | Stage: ${scene.characterStage} | Emotion: ${scene.emotion}`);
        lines.push(`Prompt: ${scene.prompt}`);
        lines.push('');
      });
    });

    const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'the_last_morning_of_meskel_storyboard.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="min-h-screen bg-[#0B0B0A] text-[#F4F1EA]">
      <header className="sticky top-0 z-40 bg-[#0B0B0A]/90 backdrop-blur-md border-b border-[#272622]">
        <div className="max-w-[1360px] mx-auto px-5 sm:px-8 h-16 flex items-center justify-between gap-8">
          <a
            href="#screening"
            className="font-serif text-xl sm:text-2xl font-semibold tracking-tight text-[#F4F1EA] whitespace-nowrap shrink-0"
          >
            The Last Morning of Meskel
          </a>

          <nav className="hidden md:flex items-center gap-7 text-sm text-[#9C978B]">
            <a
              href="#screening"
              className="hover:text-[#F4F1EA] transition-colors whitespace-nowrap shrink-0"
            >
              Screening
            </a>
            <a
              href="#storyboard"
              className="hover:text-[#F4F1EA] transition-colors whitespace-nowrap shrink-0"
            >
              Storyboard
            </a>
            <a
              href="#characters"
              className="hover:text-[#F4F1EA] transition-colors whitespace-nowrap shrink-0"
            >
              Characters
            </a>
            <a
              href="#narration"
              className="hover:text-[#F4F1EA] transition-colors whitespace-nowrap shrink-0"
            >
              Narration
            </a>
            <a
              href="#pipeline-preview"
              className="hover:text-[#F4F1EA] transition-colors whitespace-nowrap shrink-0"
            >
              Rendered Preview
            </a>
          </nav>

          <div className="flex items-center shrink-0">
            <button
              type="button"
              onClick={handleWatchFilm}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-[#E6B325] text-[#0B0B0A] text-xs font-semibold hover:bg-[#F0C13B] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Play Storyboard Preview</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-[1360px] mx-auto px-5 sm:px-8">
        <section id="screening" className="pt-10 pb-14">
          <div className="max-w-3xl mb-8">
            <p className="text-xs text-[#E6B325] tracking-wider mb-3">
              Gurage Highlands, Ethiopia · 24-scene static storyboard
            </p>
            <h1 className="font-serif text-4xl sm:text-5xl lg:text-[3.5rem] leading-[1.08] text-[#F4F1EA] text-balance">
              A celebration can fill a village with joy while leaving an empty space in one heart.
            </h1>
            <p className="text-sm sm:text-base text-[#9C978B] mt-4 max-w-2xl leading-relaxed">
              Review Mimi’s story across five years in a 24-scene storyboard. The image player is
              static; it does not yet include generated character animation or Addis narration.
            </p>
          </div>

          <AnimaticPlayer
            onSelectScene={(scene) => setActiveScene(scene)}
            externalPlaySignal={playSignal}
          />

          <section
            id="pipeline-preview"
            className="mt-10 rounded-xl border border-[#3E3B33] bg-[#141412] p-5 sm:p-7"
          >
            <div className="grid items-start gap-8">
              <video
                controls
                playsInline
                autoPlay
                preload="auto"
                aria-label={hasAmharicFilm ? 'Amharic voice-over landscape film' : 'Silent 85-second landscape visual preview with English subtitles'}
                className="aspect-video w-full rounded-lg border border-[#272622] bg-black"
              >
                <source
                  src={hasAmharicFilm ? '/videos/meskel-amharic.mp4' : '/videos/meskel-preview-no-audio.mp4'}
                  type="video/mp4"
                />
                Your browser does not support HTML video.
              </video>
              <div>
                <p className="text-xs tracking-wider text-[#E6B325]">
                  PYTHON PIPELINE RENDER · REVIEW DRAFT
                </p>
                <h2 className="mt-2 font-serif text-2xl sm:text-3xl text-[#F4F1EA]">
                  {hasAmharicFilm ? 'Amharic voice-over film' : 'The 85-second visual preview'}
                </h2>
                <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#D8D3C8]">
                  {hasAmharicFilm
                    ? 'This landscape cut uses Addis Amharic narration and English on-screen subtitles over the 10 storyboard keyframes. Each scene cuts when the spoken line ends. Gemini Omni character animation is not in this cut yet.'
                    : 'This 10-scene silent draft uses the supplied images. Generate Gemini Omni character clips and Amharic narration locally to publish the voiced film here. On-screen subtitles stay in English.'}
                </p>
                <a
                  href={hasAmharicFilm ? '/videos/meskel-amharic.mp4' : '/videos/meskel-preview-no-audio.mp4'}
                  download
                  className="mt-5 inline-flex rounded-md border border-[#E6B325]/50 px-4 py-2 text-xs font-medium text-[#E6B325] transition-colors hover:bg-[#E6B325]/10"
                >
                  {hasAmharicFilm ? 'Download Amharic film' : 'Download silent preview'}
                </a>
                <a
                  href="/subtitles/meskel.srt"
                  download
                  className="ml-3 mt-5 inline-flex rounded-md border border-[#E6B325]/50 px-4 py-2 text-xs font-medium text-[#E6B325] transition-colors hover:bg-[#E6B325]/10"
                >
                  Download English subtitles
                </a>
              </div>
            </div>
          </section>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mt-6 pt-6 border-t border-[#272622]">
            <div className="py-2">
              <p className="font-serif text-3xl text-[#F4F1EA] tabular-nums">24</p>
              <p className="text-xs text-[#9C978B] mt-1">Cinematic Storyboard Frames</p>
            </div>
            <div className="py-2">
              <p className="font-serif text-3xl text-[#F4F1EA] tabular-nums">95s</p>
              <p className="text-xs text-[#9C978B] mt-1">Timed Animatic Runtime</p>
            </div>
            <div className="py-2">
              <p className="font-serif text-3xl text-[#F4F1EA] tabular-nums">5 Acts</p>
              <p className="text-xs text-[#9C978B] mt-1">Birth to Meskel Night</p>
            </div>
            <div className="py-2">
              <p className="font-serif text-3xl text-[#F4F1EA] tabular-nums">3 Stages</p>
              <p className="text-xs text-[#9C978B] mt-1">Baby, Young & Adult Mimi</p>
            </div>
          </div>
        </section>

        <section id="storyboard" className="py-16 border-t border-[#272622]">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-10">
            <div>
              <p className="text-xs text-[#E6B325] tracking-wider mb-2">
                Complete Sequence · Scenes 01–24
              </p>
              <h2 className="font-serif text-3xl sm:text-4xl text-[#F4F1EA] text-balance">
                The 24-Scene Storyboard
              </h2>
            </div>

            <div className="flex flex-wrap items-center gap-1 p-1 bg-[#141412] border border-[#272622] rounded-lg self-start">
              <button
                type="button"
                onClick={() => setSelectedAct('all')}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  selectedAct === 'all'
                    ? 'bg-[#E6B325] text-[#0B0B0A]'
                    : 'text-[#9C978B] hover:text-[#F4F1EA]'
                }`}
              >
                All 24 Scenes
              </button>
              {ACTS.map((act) => (
                <button
                  key={act.number}
                  type="button"
                  onClick={() => setSelectedAct(act.number)}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                    selectedAct === act.number
                      ? 'bg-[#E6B325] text-[#0B0B0A]'
                      : 'text-[#9C978B] hover:text-[#F4F1EA]'
                  }`}
                >
                  Act {act.number}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredScenes.map((scene) => {
              const hasThumb = Boolean(scene.imagePath) && !failedThumbs[scene.id];
              return (
                <article
                  key={scene.id}
                  className="group bg-[#141412] border border-[#272622] hover:border-[#3E3B33] rounded-xl overflow-hidden transition-colors flex flex-col"
                >
                  <button
                    type="button"
                    onClick={() => setActiveScene(scene)}
                    className="text-left w-full flex-1 flex flex-col cursor-pointer focus-visible:outline-2 focus-visible:outline-[#E6B325]"
                  >
                    <div className="relative aspect-video w-full bg-[#090908] overflow-hidden">
                      {hasThumb ? (
                        <img
                          src={scene.imagePath}
                          alt={`Scene ${scene.code}: ${scene.title}`}
                          referrerPolicy="no-referrer"
                          onError={() =>
                            setFailedThumbs((prev) => ({ ...prev, [scene.id]: true }))
                          }
                          className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-300"
                        />
                      ) : (
                        <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-[#191815] to-[#0B0B0A] p-6 text-center">
                          <span className="font-mono text-xs text-[#E6B325]">
                            SCENE {scene.code}
                          </span>
                          <span className="font-serif text-lg text-[#F4F1EA] mt-1">
                            {scene.title}
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="p-5 flex-1 flex flex-col justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2 text-xs text-[#9C978B] font-mono tabular-nums mb-1.5">
                          <span className="text-[#E6B325]">Scene {scene.code}</span>
                          <span aria-hidden="true">·</span>
                          <span>{scene.timecodeStart}</span>
                          <span aria-hidden="true">·</span>
                          <span>{scene.durationSec}s</span>
                        </div>
                        <h3 className="font-serif text-2xl text-[#F4F1EA] group-hover:text-[#E6B325] transition-colors">
                          {scene.title}
                        </h3>
                        <p className="text-xs text-[#D8D3C8] mt-2 leading-relaxed line-clamp-2">
                          {scene.summary}
                        </p>
                      </div>

                      <div className="pt-3 border-t border-[#272622] flex items-center justify-between text-xs text-[#9C978B]">
                        <span className="truncate pr-2">{scene.camera}</span>
                        <span className="shrink-0 text-[#D8D3C8]">{scene.characterStage}</span>
                      </div>
                    </div>
                  </button>
                </article>
              );
            })}
          </div>
        </section>

        <ReferenceGallery />

        <section id="narration" className="py-16 border-t border-[#272622]">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-6 mb-10">
            <div className="max-w-2xl">
              <p className="text-xs text-[#E6B325] tracking-wider mb-2">
                Voiceover & Color Grading Arc
              </p>
              <h2 className="font-serif text-3xl sm:text-4xl text-[#F4F1EA] text-balance">
                Five-Act Script & Palette Progression
              </h2>
            </div>

            <button
              type="button"
              onClick={handleExportProductionScript}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-md border border-[#272622] text-xs font-medium text-[#F4F1EA] hover:border-[#E6B325] hover:text-[#E6B325] transition-colors whitespace-nowrap shrink-0 self-start cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Storyboard Script</span>
            </button>
          </div>

          <div className="divide-y divide-[#272622] border-y border-[#272622]">
            {ACTS.map((act) => (
              <div
                key={act.number}
                className="py-7 grid grid-cols-1 lg:grid-cols-12 gap-4 lg:gap-8 items-start"
              >
                <div className="lg:col-span-4 space-y-1">
                  <div className="text-xs font-mono tabular-nums text-[#E6B325]">
                    {act.timeRange} · {act.subtitle}
                  </div>
                  <h3 className="font-serif text-2xl text-[#F4F1EA]">{act.title}</h3>
                  <p className="text-xs text-[#9C978B]">{act.emotionalDirection}</p>
                </div>

                <div className="lg:col-span-5">
                  <p className="text-sm sm:text-base leading-relaxed text-[#F4F1EA]/95 italic">
                    “{act.narration}”
                  </p>
                </div>

                <div className="lg:col-span-3 lg:text-right">
                  <p className="text-xs text-[#9C978B]">Color & Light</p>
                  <p className="text-xs text-[#D8D3C8] mt-1 leading-relaxed">{act.paletteNote}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-[#272622] py-8">
        <div className="max-w-[1360px] mx-auto px-5 sm:px-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs text-[#9C978B]">
          <span>The Last Morning of Meskel · 24-Scene Animated Short Film Storyboard</span>
          <span>Gurage Highlands, Ethiopia · 16:9 Production Archive</span>
        </div>
      </footer>

      <SceneModal
        scene={activeScene}
        onClose={() => setActiveScene(null)}
        onNavigate={handleNavigateModal}
      />
    </div>
  );
}
