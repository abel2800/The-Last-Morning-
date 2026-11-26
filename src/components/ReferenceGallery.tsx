import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { REFERENCES } from '../data/storyboard';

export const ReferenceGallery: React.FC = () => {
  const [filter, setFilter] = useState<'all' | 'character' | 'environment'>('all');

  const items = REFERENCES.filter((ref) =>
    filter === 'all' ? true : ref.category === filter
  );

  return (
    <section id="characters" className="py-16 border-t border-[#272622]">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
        <div className="max-w-2xl">
          <p className="text-xs text-[#E6B325] tracking-wider mb-2">
            Identity Lock & World Design
          </p>
          <h2 className="font-serif text-3xl sm:text-4xl text-[#F4F1EA] text-balance">
            Three Stages of Mimi, Mama & the Gurage Highlands
          </h2>
          <p className="text-sm text-[#9C978B] mt-3 leading-relaxed">
            Every frame in the 24-scene sequence anchors on these six master references—preserving Mimi’s
            chocolate-brown coat, white diamond forehead patch, and white muzzle from newborn calf to
            five-year-old adult bull.
          </p>
        </div>

        <div className="flex items-center gap-1 p-1 bg-[#141412] border border-[#272622] rounded-lg self-start">
          {(
            [
              { id: 'all', label: 'All References' },
              { id: 'character', label: 'Characters' },
              { id: 'environment', label: 'Environments' },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilter(tab.id)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                filter === tab.id
                  ? 'bg-[#E6B325] text-[#0B0B0A]'
                  : 'text-[#9C978B] hover:text-[#F4F1EA]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {items.map((ref) => (
          <article
            key={ref.id}
            className="bg-[#141412] border border-[#272622] rounded-xl overflow-hidden flex flex-col"
          >
            <div className="aspect-video w-full bg-[#090908] overflow-hidden">
              <img
                src={ref.imagePath}
                alt={`${ref.name} — ${ref.role}`}
                referrerPolicy="no-referrer"
                className="w-full h-full object-cover"
              />
            </div>

            <div className="p-5 flex-1 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between gap-2 text-xs text-[#9C978B] mb-1.5">
                  <span>{ref.role}</span>
                  <span className="font-mono tabular-nums text-[#E6B325]">{ref.scenesUsed}</span>
                </div>
                <h3 className="font-serif text-2xl text-[#F4F1EA]">{ref.name}</h3>
                <p className="text-xs text-[#D8D3C8] mt-2 leading-relaxed">
                  {ref.traits.join(' · ')}
                </p>
              </div>

              <div className="pt-3 border-t border-[#272622] flex items-center justify-between">
                <span className="text-xs text-[#9C978B]">
                  {ref.stage ? `Stage: ${ref.stage}` : 'Master Location'}
                </span>
                <a
                  href={ref.imagePath}
                  download={`${ref.id}_reference.jpg`}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-[#E6B325] hover:underline whitespace-nowrap"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Save Ref</span>
                </a>
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
};
