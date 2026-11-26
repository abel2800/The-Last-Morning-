export interface ReferenceAsset {
  id: string;
  name: string;
  role: string;
  category: 'character' | 'environment';
  stage?: string;
  scenesUsed: string;
  traits: string[];
  imagePath: string;
}

export interface SceneItem {
  id: number;
  code: string;
  actNumber: number;
  actTitle: string;
  title: string;
  durationSec: number;
  timecodeStart: string;
  camera: string;
  emotion: string;
  characterStage: 'Landscape' | 'Baby Mimi & Mama' | 'Baby Mimi' | 'Young Mimi' | 'Young Mimi & Mama' | 'Adult Mimi' | 'Adult Mimi & Mama' | 'Mama' | 'Village & Family';
  titleCard?: string;
  summary: string;
  prompt: string;
  imagePath: string;
  colorTone: 'warm' | 'golden' | 'muted' | 'cool' | 'nocturne';
}

export interface ActInfo {
  number: number;
  title: string;
  subtitle: string;
  timeRange: string;
  emotionalDirection: string;
  narration: string;
  paletteNote: string;
}

export const FILM_META = {
  title: 'The Last Morning of Meskel',
  runtime: '95s',
  sceneCount: 24,
  aspectRatio: '16:9',
  format: '3D Animation',
  setting: 'Gurage Highlands, Ethiopia',
  centralMessage:
    "A celebration can fill a village with happiness while leaving an empty space in someone's heart.",
};

export const ACTS: ActInfo[] = [
  {
    number: 1,
    title: 'Act 1 — A Little Life Begins',
    subtitle: 'Birth & First Warmth',
    timeRange: '0:00 – 0:25',
    emotionalDirection: 'Warmth, innocence, safety, motherhood',
    narration:
      'In the beautiful hills of Gurage, beneath the morning sun, a little life began. His world was small, but it was perfect. His mother’s warmth was everything he knew.',
    paletteNote: 'Golden sunrise light, warm straw tones, gentle shadows',
  },
  {
    number: 2,
    title: 'Act 2 — The Years of Growing Up',
    subtitle: 'Playful Childhood to Strong Youth',
    timeRange: '0:25 – 0:59',
    emotionalDirection: 'Joy, curiosity, freedom, passage of years',
    narration:
      'He ran, he played, he chased butterflies. Seasons changed, and years passed. The little calf grew into a strong, beautiful bull. But no matter how big he became, he was still Mama’s little one.',
    paletteNote: 'Vibrant highland greens, bright daylight, golden afternoon glow',
  },
  {
    number: 3,
    title: 'Act 3 — The Decision',
    subtitle: 'Meskel Approaches Again',
    timeRange: '0:59 – 1:16',
    emotionalDirection: 'Anticipation, tradition, quiet conflict, bittersweet tenderness',
    narration:
      'Meskel came around once again. The family prepared for their celebration. And this time, they made a decision. Mimi would be part of their feast.',
    paletteNote: 'Late-afternoon amber fading toward dusk and cooler shadows',
  },
  {
    number: 4,
    title: 'Act 4 — The Last Morning',
    subtitle: 'Separation & Absence',
    timeRange: '1:16 – 1:26',
    emotionalDirection: 'Silence, confusion, separation, maternal grief',
    narration:
      'That morning, Mimi left the familiar farm. Mama watched him go. She had watched him take his first steps. Now she could only watch him leave.',
    paletteNote: 'Muted cool morning blues, desaturated earth, quiet empty spaces',
  },
  {
    number: 5,
    title: 'Act 5 — Two Different Worlds',
    subtitle: 'Celebration & Memory',
    timeRange: '1:26 – 1:35',
    emotionalDirection: 'Contrast, community joy vs. private sorrow, remembrance',
    narration:
      'The village celebrated Meskel. But somewhere, a mother was missing her little one. Every celebration has a story. Some are never heard.',
    paletteNote: 'Deep indigo night contrasted with Demera firelight and single gold bloom',
  },
];

export const REFERENCES: ReferenceAsset[] = [
  {
    id: 'mimi-baby',
    name: 'Baby Mimi',
    role: 'Newborn Calf (Stage 1)',
    category: 'character',
    stage: 'Newborn',
    scenesUsed: 'Scenes 02–10',
    traits: [
      'Chocolate-brown fur',
      'White diamond forehead patch',
      'White muzzle & pinkish nose',
      'Large dark-brown eyes',
    ],
    imagePath: '/src/assets/images/ref_mimi_baby_1795612873334.jpg',
  },
  {
    id: 'mimi-young',
    name: 'Young Mimi',
    role: 'Adolescent Bull (Stage 2)',
    category: 'character',
    stage: '3 Years Later',
    scenesUsed: 'Scenes 11–13',
    traits: [
      'Identical white forehead patch',
      'Developing muscular chest',
      'Longer legs & thicker neck',
      'Small emerging horn buds',
    ],
    imagePath: '/src/assets/images/ref_mimi_young_1795612891730.jpg',
  },
  {
    id: 'mimi-adult',
    name: 'Adult Mimi',
    role: 'Mature Bull (Stage 3)',
    category: 'character',
    stage: '5 Years Old',
    scenesUsed: 'Scenes 14–19',
    traits: [
      'Broad shoulders & full horns',
      'Exact chocolate-brown coat',
      'Preserved forehead diamond',
      'Gentle expressive eyes',
    ],
    imagePath: '/src/assets/images/ref_mimi_adult_1795612893315.jpg',
  },
  {
    id: 'mama',
    name: 'Mama',
    role: 'Mother Cow',
    category: 'character',
    stage: 'Constant',
    scenesUsed: 'Scenes 02–06, 13, 17–23',
    traits: [
      'Medium-brown coat',
      'Distinctive white patches',
      'Woven highland halter',
      'Protective maternal gaze',
    ],
    imagePath: '/src/assets/images/ref_mama_cow_1795612872559.jpg',
  },
  {
    id: 'gurage',
    name: 'Gurage Highlands',
    role: 'Village & Meadow Environment',
    category: 'environment',
    scenesUsed: 'Scenes 01, 07–12, 14–15, 22',
    traits: [
      'Rolling green hills & mist',
      'Traditional thatched round homes',
      'Eucalyptus & winding dirt paths',
      'Wildflowers & Adey Abeba',
    ],
    imagePath: '/src/assets/images/ref_gurage_hills_1795612873986.jpg',
  },
  {
    id: 'farm',
    name: 'The Family Farm',
    role: 'Cowshed & Homestead',
    category: 'environment',
    scenesUsed: 'Scenes 02–06, 13, 16, 19–21',
    traits: [
      'Timber-beam cowshed',
      'Clean golden straw bedding',
      'Open wooden doorway',
      'Weathered paddock fence',
    ],
    imagePath: '/src/assets/images/ref_family_farm_1795612874780.jpg',
  },
];

export const SCENES: SceneItem[] = [
  {
    id: 1,
    code: '01',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: 'The Hills of Gurage',
    durationSec: 4,
    timecodeStart: '0:00',
    camera: 'Extreme wide establishing shot',
    emotion: 'Peace and wonder',
    characterStage: 'Landscape',
    summary: 'Golden sunrise spills volumetric rays over mist-draped Gurage hills and traditional rural homesteads.',
    prompt:
      'Extreme wide aerial-style establishing shot of the fictional Gurage countryside in Ethiopia at early golden sunrise. Soft morning mist floats between distant mountains while traditional rural thatched homes sit peacefully among lush green hills.',
    imagePath: '/src/assets/images/scene_01_1795612894713.jpg',
    colorTone: 'golden',
  },
  {
    id: 2,
    code: '02',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: 'A New Life',
    durationSec: 4,
    timecodeStart: '0:04',
    camera: 'Eye-level medium-wide shot',
    emotion: 'Tenderness and discovery',
    characterStage: 'Baby Mimi & Mama',
    summary: 'Inside the quiet straw-lined cowshed, newborn Mimi rests beside Mama as morning dust motes dance in the sunbeam.',
    prompt:
      'Inside a traditional Ethiopian cowshed, newborn calf Mimi lies gently on golden straw beside his mother Mama. A warm sunbeam enters through the wooden doorway illuminating floating dust particles.',
    imagePath: '/src/assets/images/scene_02_1795612895042.jpg',
    colorTone: 'warm',
  },
  {
    id: 3,
    code: '03',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: "A Mother's First Touch",
    durationSec: 4,
    timecodeStart: '0:08',
    camera: 'Intimate tight close-up',
    emotion: 'Unconditional love',
    characterStage: 'Baby Mimi & Mama',
    summary: 'Mama lowers her head to softly nuzzle Mimi’s forehead; Mimi closes his eyes peacefully against her muzzle.',
    prompt:
      'Intimate tight cinematic close-up of Mama gently cleaning her newborn calf Mimi, touching his forehead with her muzzle while Mimi closes his eyes peacefully. Shallow depth of field and golden side lighting.',
    imagePath: '/src/assets/images/scene_03_1795612896854.jpg',
    colorTone: 'warm',
  },
  {
    id: 4,
    code: '04',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: 'First Milk',
    durationSec: 5,
    timecodeStart: '0:12',
    camera: 'Medium side-angle shot',
    emotion: 'Security and nourishment',
    characterStage: 'Baby Mimi & Mama',
    summary: 'Tiny Mimi drinks comfortably beneath Mama inside the calm, sunlit shelter as she watches gently over him.',
    prompt:
      'Medium side-angle shot inside the peaceful wooden cowshed. Little newborn Mimi stands beneath Mama drinking milk while Mama stands patient and affectionate in soft golden morning light.',
    imagePath: '/src/assets/images/scene_04_1795612896071.jpg',
    colorTone: 'warm',
  },
  {
    id: 5,
    code: '05',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: 'Learning to Stand',
    durationSec: 4,
    timecodeStart: '0:17',
    camera: 'Low-angle medium shot',
    emotion: 'Innocence and hope',
    characterStage: 'Baby Mimi & Mama',
    summary: 'On four delicate, unsteady legs spread wide in the straw, Mimi finds his balance while Mama guards him closely.',
    prompt:
      'Low-angle medium shot inside the cowshed. Newborn calf Mimi spreads his four delicate legs on shifting golden straw, attempting to stand for the first time while Mama watches protectively behind him.',
    imagePath: '/src/assets/images/scene_05_1795612899091.jpg',
    colorTone: 'warm',
  },
  {
    id: 6,
    code: '06',
    actNumber: 1,
    actTitle: 'A Little Life Begins',
    title: 'Together in the Sunlight',
    durationSec: 4,
    timecodeStart: '0:21',
    camera: 'Wide peaceful composition',
    emotion: 'Belonging',
    characterStage: 'Baby Mimi & Mama',
    summary: 'Outside the shelter, Mama and Mimi bask together in early morning warmth against the emerald highland hills.',
    prompt:
      'Wide peaceful composition outside the traditional farm shelter. Mimi rests nestled against Mama’s front legs in warm morning sunlight with wooden fences and green highland hills behind.',
    imagePath: '/src/assets/images/scene_06_1795612900882.jpg',
    colorTone: 'golden',
  },
  {
    id: 7,
    code: '07',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'The First Adventure',
    durationSec: 4,
    timecodeStart: '0:25',
    camera: 'Low-angle tracking shot',
    emotion: 'Freedom',
    characterStage: 'Baby Mimi',
    summary: 'Hooves lifted above wild meadow grass, ears bouncing in the wind, Mimi sprints through sunlit freedom.',
    prompt:
      'Low-angle tracking shot of baby calf Mimi joyfully running through a lush green meadow in the Gurage highlands, hooves lifted above the grass, bright morning sunlight.',
    imagePath: '/src/assets/images/scene_07_1795612917932.jpg',
    colorTone: 'golden',
  },
  {
    id: 8,
    code: '08',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'Butterflies',
    durationSec: 4,
    timecodeStart: '0:29',
    camera: 'Wide action shot',
    emotion: 'Curiosity',
    characterStage: 'Baby Mimi',
    summary: 'Mimi bounds left-to-right across a wildflower pasture chasing an arc of colorful highland butterflies.',
    prompt:
      'Wide cinematic action shot of baby calf Mimi playfully chasing colorful butterflies from left to right across a sunlit meadow filled with small wildflowers.',
    imagePath: '/src/assets/images/scene_08_1795612918669.jpg',
    colorTone: 'golden',
  },
  {
    id: 9,
    code: '09',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'A Little Discovery',
    durationSec: 4,
    timecodeStart: '0:33',
    camera: 'Extreme eye-level close-up',
    emotion: 'Wonder',
    characterStage: 'Baby Mimi',
    summary: 'Head tilted and ears forward, Mimi gazes with quiet amazement at a delicate yellow butterfly on a wildflower.',
    prompt:
      'Extreme close-up at Mimi’s eye level watching a small yellow butterfly resting on a wildflower, dark-brown eyes filled with wonder against a golden blurred meadow.',
    imagePath: '/src/assets/images/scene_09_1795612986697.jpg',
    colorTone: 'golden',
  },
  {
    id: 10,
    code: '10',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'The Little Stream',
    durationSec: 4,
    timecodeStart: '0:37',
    camera: 'Low side-angle shot',
    emotion: 'Peace',
    characterStage: 'Baby Mimi',
    summary: 'Standing over smooth river stones, Mimi drinks cool mountain water while his reflection shimmers on the stream.',
    prompt:
      'Low side-angle shot of baby calf Mimi standing beside a crystal-clear mountain stream, lowering his head to drink fresh water with his reflection visible on the surface.',
    imagePath: '/src/assets/images/scene_10_1795612986920.jpg',
    colorTone: 'golden',
  },
  {
    id: 11,
    code: '11',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'Three Years Later',
    durationSec: 5,
    timecodeStart: '0:41',
    camera: 'Wide cinematic shot',
    emotion: 'Nostalgic growth',
    characterStage: 'Young Mimi',
    titleCard: 'THREE YEARS LATER',
    summary: 'In the same sunlit meadow, Mimi stands taller and stronger as a young adolescent bull, still wearing his white forehead diamond.',
    prompt:
      'Wide cinematic time-passage shot of young adolescent bull Mimi, three years older and noticeably taller and stronger with small horn buds, standing in the same green highland meadow.',
    imagePath: '/src/assets/images/scene_11_1795612928059.jpg',
    colorTone: 'golden',
  },
  {
    id: 12,
    code: '12',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'A Strong Young Bull',
    durationSec: 4,
    timecodeStart: '0:46',
    camera: 'Low-angle medium-wide shot',
    emotion: 'Confidence and vitality',
    characterStage: 'Young Mimi',
    summary: 'Developing a broad chest and thicker neck, adolescent Mimi stands calmly in the emerald pasture.',
    prompt:
      'Low-angle medium-wide shot of adolescent bull Mimi showing his developing muscular chest, thicker neck, and peaceful confident gaze in the sunlit pasture.',
    imagePath: '/src/assets/images/scene_12_1795613048227.jpg',
    colorTone: 'golden',
  },
  {
    id: 13,
    code: '13',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'Mama Watches Him Grow',
    durationSec: 4,
    timecodeStart: '0:50',
    camera: 'Medium-wide cinematic shot',
    emotion: 'Tender pride',
    characterStage: 'Young Mimi & Mama',
    summary: 'Now nearly as tall as Mama, young Mimi lowers his head affectionately as she touches his cheek with her muzzle.',
    prompt:
      'Medium-wide shot at the family farm where young bull Mimi, now almost as tall as Mama, lowers his head affectionately as Mama gently touches his face with her muzzle.',
    imagePath: '/src/assets/images/scene_13_1795613051010.jpg',
    colorTone: 'warm',
  },
  {
    id: 14,
    code: '14',
    actNumber: 2,
    actTitle: 'The Years of Growing Up',
    title: 'The Adult Bull',
    durationSec: 5,
    timecodeStart: '0:54',
    camera: 'Low-angle hero shot',
    emotion: 'Strength and maturity',
    characterStage: 'Adult Mimi',
    summary: 'Five years on, Mimi is a magnificent, gentle adult bull with curved horns and broad shoulders standing proud in the highlands.',
    prompt:
      'Low-angle full-body hero shot of fully grown five-year-old adult bull Mimi with broad shoulders, thick neck, naturally curved horns, and exact chocolate-brown coat and white forehead diamond.',
    imagePath: '/src/assets/images/scene_14_1795613050340.jpg',
    colorTone: 'golden',
  },
  {
    id: 15,
    code: '15',
    actNumber: 3,
    actTitle: 'The Decision',
    title: 'Meskel Approaches Again',
    durationSec: 4,
    timecodeStart: '0:59',
    camera: 'Wide village establishing shot',
    emotion: 'Season returning',
    characterStage: 'Village & Family',
    summary: 'Years later, yellow Adey Abeba flowers bloom along village paths as neighbors gather to prepare for Meskel.',
    prompt:
      'Wide cinematic shot of the Gurage village several years later as yellow Meskel Adey Abeba flowers bloom along the paths and villagers prepare decorations in golden afternoon light.',
    imagePath: '/src/assets/images/scene_15_1795613051261.jpg',
    colorTone: 'warm',
  },
  {
    id: 16,
    code: '16',
    actNumber: 3,
    actTitle: 'The Decision',
    title: "The Family's Decision",
    durationSec: 5,
    timecodeStart: '1:03',
    camera: 'Medium-wide composition',
    emotion: 'Quiet gravity',
    characterStage: 'Village & Family',
    summary: 'Beside the wooden farm fence, the family speaks quietly while looking thoughtfully toward adult Mimi grazing nearby.',
    prompt:
      'Medium-wide emotional shot at the rural farm. A small Ethiopian family stands in the foreground discussing Meskel preparations while looking thoughtfully toward adult bull Mimi near the wooden fence.',
    imagePath: '/src/assets/images/scene_16_1795613053561.jpg',
    colorTone: 'muted',
  },
  {
    id: 17,
    code: '17',
    actNumber: 3,
    actTitle: 'The Decision',
    title: 'The Last Beautiful Afternoon',
    durationSec: 4,
    timecodeStart: '1:08',
    camera: 'Wide peaceful landscape',
    emotion: 'Unaware innocence',
    characterStage: 'Adult Mimi & Mama',
    summary: 'Unaware of what awaits tomorrow, adult Mimi grazes in warm sunset light while Mama watches from the distant farm.',
    prompt:
      'Wide peaceful sunset shot of adult bull Mimi grazing peacefully in the foreground meadow while his mother Mama stands far in the distance near the farm shelter.',
    imagePath: '/src/assets/images/scene_17_1795613054520.jpg',
    colorTone: 'warm',
  },
  {
    id: 18,
    code: '18',
    actNumber: 3,
    actTitle: 'The Decision',
    title: 'Mother and Son',
    durationSec: 4,
    timecodeStart: '1:12',
    camera: 'Intimate medium close-up',
    emotion: 'Unconditional love & callback',
    characterStage: 'Adult Mimi & Mama',
    summary: 'Echoing his first morning, the massive adult bull bends down to gently press his nose against Mama’s in deep orange sunset light.',
    prompt:
      'Intimate medium close-up at orange sunset. Huge adult bull Mimi lowers his horned head gently to touch noses with his smaller mother Mama in a poignant callback to his birth.',
    imagePath: '/src/assets/images/scene_18_1795613056330.jpg',
    colorTone: 'warm',
  },
  {
    id: 19,
    code: '19',
    actNumber: 4,
    actTitle: 'The Last Morning',
    title: 'The Morning of Separation',
    durationSec: 4,
    timecodeStart: '1:16',
    camera: 'Medium-wide cinematic shot',
    emotion: 'Confusion and longing',
    characterStage: 'Adult Mimi & Mama',
    summary: 'In cool misty dawn light, a family member waits to lead Mimi away; Mimi turns back and locks eyes with Mama.',
    prompt:
      'Cool misty morning at the farm. Adult bull Mimi stands beside Mama while a family member waits in the background to lead him away. Mimi turns back, locking eyes with his mother.',
    imagePath: '/src/assets/images/scene_19_1795613054671.jpg',
    colorTone: 'cool',
  },
  {
    id: 20,
    code: '20',
    actNumber: 4,
    actTitle: 'The Last Morning',
    title: 'The Empty Farm',
    durationSec: 3,
    timecodeStart: '1:20',
    camera: 'Static wide shot',
    emotion: 'Absence and silence',
    characterStage: 'Landscape',
    summary: 'Inside the quiet cowshed, golden straw lies undisturbed where Mimi once slept; cold morning air fills the open doorway.',
    prompt:
      'Static wide shot of the empty wooden cowshed after Mimi has been taken away. Golden straw remains undisturbed on the floor beneath soft cool morning light through the open doorway.',
    imagePath: '/src/assets/images/scene_20_1795613133065.jpg',
    colorTone: 'cool',
  },
  {
    id: 21,
    code: '21',
    actNumber: 4,
    actTitle: 'The Last Morning',
    title: 'Mama Waits',
    durationSec: 3,
    timecodeStart: '1:23',
    camera: 'Rear three-quarter shot',
    emotion: 'Quiet maternal grief',
    characterStage: 'Mama',
    summary: 'Standing completely alone at the farm doorway with lowered head, Mama gazes out toward the empty green pasture.',
    prompt:
      'Rear three-quarter cinematic shot of Mama standing alone at the farm doorway in cool blue dawn light, head slightly lowered, gazing toward the distant pasture and village.',
    imagePath: '/src/assets/images/scene_21_1795613133880.jpg',
    colorTone: 'cool',
  },
  {
    id: 22,
    code: '22',
    actNumber: 5,
    actTitle: 'Two Different Worlds',
    title: 'Meskel Celebration',
    durationSec: 3,
    timecodeStart: '1:26',
    camera: 'Wide cinematic shot',
    emotion: 'Community joy',
    characterStage: 'Village & Family',
    summary: 'At dusk, the village gathers in white traditional garments around the blazing Demera bonfire under a deep indigo sky.',
    prompt:
      'Wide evening shot of the Gurage village celebrating Meskel around a glowing golden-orange Demera bonfire beneath a deep blue sky, villagers gathered in traditional Ethiopian clothing.',
    imagePath: '/src/assets/images/scene_22_1795613134966.jpg',
    colorTone: 'golden',
  },
  {
    id: 23,
    code: '23',
    actNumber: 5,
    actTitle: 'Two Different Worlds',
    title: 'Two Different Worlds',
    durationSec: 3,
    timecodeStart: '1:29',
    camera: 'Wide silhouette composition',
    emotion: 'Public joy vs. private grief',
    characterStage: 'Mama',
    summary: 'Under quiet moonlight on the dark hillside, Mama stands utterly alone watching the tiny distant glow of the village bonfire.',
    prompt:
      'Wide cinematic night composition of Mama standing completely alone in the dark moonlit countryside, watching the warm golden glow of the distant village Demera bonfire far below.',
    imagePath: '/src/assets/images/scene_23_1795613136544.jpg',
    colorTone: 'nocturne',
  },
  {
    id: 24,
    code: '24',
    actNumber: 5,
    actTitle: 'Two Different Worlds',
    title: 'Some Stories Are Never Heard',
    durationSec: 3,
    timecodeStart: '1:32',
    camera: 'Extreme macro close-up',
    emotion: 'Memory and reflection',
    characterStage: 'Landscape',
    summary: 'A single yellow Adey Abeba flower catches a soft beam of golden light against deep darkness, leaving quiet space for remembrance.',
    prompt:
      'Extreme macro close-up of a single delicate yellow Meskel flower illuminated by a gentle golden beam against a deep dark atmospheric background with generous negative space.',
    imagePath: '/src/assets/images/scene_24_1795613135711.jpg',
    colorTone: 'nocturne',
  },
];
