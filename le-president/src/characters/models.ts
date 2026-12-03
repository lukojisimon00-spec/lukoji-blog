/** Character models: proportions (1000-unit tall box, feet at y=0), face and wardrobe.
 * A model is pure data: new characters (next episodes) are new entries, same rig. */

export type Body = {
  headY: number; headR: number; headH: number;   // head centre y, half width, half height
  neckY: number; shY: number; shW: number;        // shoulder line and half width
  hipY: number; hipW: number;                     // hip joint line and half spacing
  thigh: number; shin: number; upper: number; fore: number;
  legW: number; armW: number; hand: number; foot: number;
  belly: number;                                  // 0..1 waist bulge
};

export type Face = {
  shape: 'mobutu' | 'round' | 'oval' | 'child' | 'long';
  skin: string; skinDark: string;
  eyes: 'adult' | 'child';
  nose: 'broad' | 'small' | 'euro';
  jowls?: boolean; lines?: number;          // age lines 0..1
  mustache?: string; beard?: string;
  glasses?: 'thick' | 'thin' | 'dark';
  hair: 'short' | 'receding' | 'kid' | 'none' | 'straight';
  hairCol: string; greySides?: boolean;
  hat?: 'toque' | 'headwrap' | 'cap' | 'kepi' | 'pith';
  hatCol?: string;
  earrings?: boolean;
};

export type Outfit = {
  kind: 'abacost' | 'shirt' | 'tee' | 'pagne' | 'uniform' | 'suit';
  top: string; bottom: string; shoes: string;
  shorts?: boolean; scarf?: string; pattern?: string; tie?: string;
  pinstripe?: boolean; sleeves?: 'short' | 'long'; barefoot?: boolean;
  prop?: 'cane' | 'basin' | 'none';
};

export type Model = {id: string; name: string; body: Body; face: Face; outfit: Outfit};

const ADULT: Body = {
  headY: -868, headR: 74, headH: 92, neckY: -770, shY: -735, shW: 112, hipY: -455, hipW: 46,
  thigh: 232, shin: 218, upper: 158, fore: 142, legW: 64, armW: 52, hand: 26, foot: 44, belly: 0.2,
};
const CHILD: Body = {
  headY: -770, headR: 150, headH: 168, neckY: -600, shY: -575, shW: 92, hipY: -335, hipW: 40,
  thigh: 165, shin: 152, upper: 118, fore: 104, legW: 56, armW: 44, hand: 26, foot: 40, belly: 0.35,
};

const MOB_SKIN = '#5d3621', MOB_DARK = '#432617';

export const MOBUTU_OLD: Model = {
  id: 'mobutu-old', name: 'MOBUTU SESE SEKO',
  body: {...ADULT, shW: 122, hipW: 50, legW: 70, armW: 56, belly: 0.55},
  face: {shape: 'mobutu', skin: MOB_SKIN, skinDark: MOB_DARK, eyes: 'adult', nose: 'broad', jowls: true, lines: 1,
    mustache: '#4a4440', glasses: 'thick', hair: 'receding', hairCol: '#2a2420', greySides: true, hat: 'toque'},
  outfit: {kind: 'abacost', top: '#6c7682', bottom: '#646e7a', shoes: '#1d1a19', scarf: '#c8c6c0', pinstripe: true, prop: 'cane'},
};

export const MOBUTU_ADULT: Model = {
  ...MOBUTU_OLD, id: 'mobutu-adult',
  body: {...ADULT, shW: 118, hipW: 48, legW: 66, armW: 54, belly: 0.35},
  face: {...MOBUTU_OLD.face, lines: 0.5, greySides: false, mustache: '#1c1410'},
};

export const MOBUTU_CHILD: Model = {
  id: 'mobutu-child', name: 'JOSEPH-DÉSIRÉ',
  body: CHILD,
  face: {shape: 'child', skin: '#64391f', skinDark: '#4a2915', eyes: 'child', nose: 'broad', hair: 'kid', hairCol: '#1a1210'},
  outfit: {kind: 'tee', top: '#efe6d2', bottom: '#8a6a42', shoes: '#4a2c1a', shorts: true, sleeves: 'short', barefoot: true},
};

export const VILLAGE_WOMAN: Model = {
  id: 'woman', name: 'VOISINE',
  body: {...ADULT, shW: 100, hipW: 44, legW: 58, armW: 46, belly: 0.3, headR: 70},
  face: {shape: 'round', skin: '#6e4127', skinDark: '#52301b', eyes: 'adult', nose: 'broad', hair: 'none', hairCol: '#1a1210',
    hat: 'headwrap', hatCol: '#e2a136', earrings: true},
  outfit: {kind: 'pagne', top: '#c4542a', bottom: '#c4542a', pattern: '#f3c641', shoes: '#4a2c1a', sleeves: 'short', prop: 'basin'},
};

export const VILLAGE_MAN: Model = {
  id: 'man', name: 'PÊCHEUR',
  body: {...ADULT, shW: 108, legW: 60, armW: 50, belly: 0.1},
  face: {shape: 'oval', skin: '#5a341f', skinDark: '#40240f', eyes: 'adult', nose: 'broad', hair: 'short', hairCol: '#16100c', mustache: '#16100c'},
  outfit: {kind: 'shirt', top: '#3f7f86', bottom: '#5b4a3a', shoes: '#3a2a20', sleeves: 'short'},
};

export const VILLAGE_KID: Model = {
  id: 'kid', name: 'AMI',
  body: {...CHILD, headR: 142},
  face: {shape: 'child', skin: '#7a4a2c', skinDark: '#5a341d', eyes: 'child', nose: 'small', hair: 'kid', hairCol: '#1a1210'},
  outfit: {kind: 'tee', top: '#d9922e', bottom: '#4a5a6a', shoes: '#4a2c1a', shorts: true, sleeves: 'short', barefoot: true},
};
