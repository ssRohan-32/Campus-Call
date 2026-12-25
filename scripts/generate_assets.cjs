const fs = require('fs');
const path = require('path');

const base = path.join('f:', 'Studies', 'CSE447', 'P[ROJECT', 'frontend', 'public', 'images');
fs.mkdirSync(path.join(base, 'rewards'), { recursive: true });
fs.mkdirSync(path.join(base, 'partners'), { recursive: true });

function rewardSvg(bg1, bg2, accent, title, sub, iconPath) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" fill="none">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="640" y2="360" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="${bg1}"/>
      <stop offset="100%" stop-color="${bg2}"/>
    </linearGradient>
  </defs>
  <rect width="640" height="360" rx="0" fill="url(#g)"/>
  <circle cx="540" cy="70" r="130" fill="${accent}" fill-opacity="0.14"/>
  <circle cx="110" cy="310" r="95" fill="#ffffff" fill-opacity="0.06"/>
  <rect x="44" y="44" width="76" height="76" rx="20" fill="#ffffff" fill-opacity="0.16" stroke="#ffffff" stroke-opacity="0.28"/>
  <g transform="translate(62 62)" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" fill="none">
    ${iconPath}
  </g>
  <text x="44" y="218" fill="#ffffff" fill-opacity="0.78" font-family="Inter, Arial, sans-serif" font-size="16" font-weight="600" letter-spacing="1.6">${sub.toUpperCase()}</text>
  <text x="44" y="264" fill="#ffffff" font-family="Plus Jakarta Sans, Inter, Arial, sans-serif" font-size="36" font-weight="800">${title}</text>
  <rect x="44" y="294" width="120" height="6" rx="3" fill="${accent}"/>
</svg>`;
}

const rewards = {
  'coffee.svg': rewardSvg('#0B1E3B', '#19376D', '#38BDF8', '20% Off Coffee', 'Brew & Byte Cafe', '<path d="M17 8h1a4 4 0 1 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/><line x1="6" y1="2" x2="6" y2="4"/><line x1="10" y1="2" x2="10" y2="4"/><line x1="14" y1="2" x2="14" y2="4"/>'),
  'book.svg': rewardSvg('#0F274C', '#0284C7', '#A7F3D0', 'BDT 250 Voucher', 'Batighor Campus Press', '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>'),
  'print.svg': rewardSvg('#19376D', '#2D5C94', '#38BDF8', '100 Print Pages', 'Khatam Print & Bind', '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect width="12" height="8" x="6" y="14"/>'),
  'tech.svg': rewardSvg('#071428', '#0F274C', '#10B981', 'BDT 500 Tech Off', 'TechNest Accessories', '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>'),
  'lunch.svg': rewardSvg('#064E3B', '#047857', '#38BDF8', 'Power Lunch Bowl', 'GreenBowl Kitchen', '<path d="M3 11h18"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 3v4"/><path d="M8 4v2"/><path d="M16 4v2"/>'),
  'fitness.svg': rewardSvg('#0B1E3B', '#0369A1', '#34D399', '7-Day Gym Pass', 'CampusFit Studio', '<path d="m6.5 6.5 11 11"/><path d="m21 21-1-1"/><path d="m3 3 1 1"/><path d="m18 22 4-4"/><path d="m2 6 4-4"/>'),
  'coldbrew.svg': rewardSvg('#1E3A5F', '#0B1E3B', '#38BDF8', 'Free Cold Brew', 'Brew & Byte Cafe', '<path d="M17 8h1a4 4 0 1 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/>'),
  'stationery.svg': rewardSvg('#19376D', '#047857', '#BAE6FD', '15% Off Supplies', 'Batighor Campus Press', '<path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/>'),
};

for (const [file, svg] of Object.entries(rewards)) {
  fs.writeFileSync(path.join(base, 'rewards', file), svg, 'utf8');
}

function partnerSvg(bg, fg, initials) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
  <rect width="120" height="120" rx="28" fill="${bg}"/>
  <text x="60" y="72" text-anchor="middle" fill="${fg}" font-family="Plus Jakarta Sans, Inter, Arial, sans-serif" font-size="38" font-weight="800">${initials}</text>
</svg>`;
}

const partners = {
  'cafe.svg': ['#0F274C', '#38BDF8', 'BB'],
  'books.svg': ['#19376D', '#FFFFFF', 'BP'],
  'print.svg': ['#0284C7', '#FFFFFF', 'KP'],
  'tech.svg': ['#0B1E3B', '#10B981', 'TN'],
  'dining.svg': ['#059669', '#FFFFFF', 'GB'],
  'fitness.svg': ['#0369A1', '#A7F3D0', 'CF'],
};

for (const [file, [bg, fg, init]] of Object.entries(partners)) {
  fs.writeFileSync(path.join(base, 'partners', file), partnerSvg(bg, fg, init), 'utf8');
}
console.log('Generated local SVG artwork assets.');
