const PATHS = {
  home: "M3 11l9-8 9 8v10h-7v-6h-4v6H3z",
  search: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5L21 21",
  plus: "M12 3v18M3 12h18",
  shield: "M12 2l9 4-1 8-3 5-5 3-5-3-3-5-1-8zM8 12l3 3 5-6",
  user: "M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21v-3l3-4h10l3 4v3",
  settings: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
  bell: "M5 18V11a7 7 0 0 1 14 0v7M3 18h18M10 21h4",
  heart: "M12 20.5C3 14 3 9.500 4.500 6.500 6.500 3 10.500 3.500 12 7c1.500-3.500 5.500-4 7.500-.5C21 9.500 21 14 12 20.500z",
  comment: "M3 4h18v13H11l-6 5v-5H3z",
  share: "M13 5l8 6-8 6v-4c-5 0-8 2-10 6 0-6 4-10 10-10z",
  link: "M9 15H7a4 4 0 0 1 0-8h3a4 4 0 0 1 4 4M15 9h2a4 4 0 0 1 0 8h-3a4 4 0 0 1-4-4",
  arrow: "M4 12h16M14 6l6 6-6 6",
  play: "M7 4l13 8-13 8z",
  pause: "M8 4v16M16 4v16",
  image: "M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 5",
  audio: "M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4",
  video: "M3 6h12v12H3zM15 10l6-3v10l-6-3z",
  flag: "M5 21V4h13l-3 5 3 5H5",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
