import { num, palette, type Content } from "./common";
export function stories(a: number[], j: number, data: Content) {
  const out: { i: number; v: number; t: string; weight: number }[] = [];
  for (let i = 4 * j; i < 4 * j + 4; i++) {
    const v = a[i],
      t = data.stories[i][v];
    if (!t || (j === 2 && v === 3 && out.some((x) => x.v === 3))) continue;
    out.push({ i, v, t, weight: j === 4 ? -v : v });
  }
  const filtered =
    j === 2 && out.some((x) => x.v < 2 || (x.i === 8 && x.v === 2))
      ? out.filter((x) => x.v !== 3)
      : out;
  return filtered.length
    ? filtered.sort((a, b) => a.weight - b.weight || b.i - a.i)
    : [{ t: data.empty[j], i: -1 }];
}
export function cardPNG(
  data: Content,
  lines: { t: string }[],
  s: { tag: string; hideBonus: boolean },
  logo: HTMLImageElement,
  city: HTMLImageElement,
) {
  const c = document.createElement("canvas");
  c.width = 1080;
  c.height = 1920;
  const ctx = c.getContext("2d")!,
    purple = "#6020bf",
    ink = "#291546";
  function rect(
    x: number,
    y: number,
    w: number,
    h: number,
    r: number,
    fill: string,
  ) {
    ctx.fillStyle = fill;
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.fill();
  }
  function txt(
    t: string,
    x: number,
    y: number,
    size: number,
    color: string,
    weight = 700,
    maxWidth = 930,
  ) {
    ctx.font = weight + " " + size + "px Arial,sans-serif";
    ctx.fillStyle = color;
    ctx.fillText(t, x, y, maxWidth);
  }
  function multi(
    t: string,
    x: number,
    y: number,
    w: number,
    max: number,
    size: number,
    color: string,
    bold: boolean,
  ) {
    let rows: string[] = [];
    for (; size >= 22; size--) {
      ctx.font = (bold ? 700 : 400) + " " + size + "px Arial,sans-serif";
      rows = [""];
      for (let word of t.split(/\s+/)) {
        let z = rows.length - 1,
          next = rows[z] ? rows[z] + " " + word : word;
        if (ctx.measureText(next).width > w && rows[z]) rows.push(word);
        else rows[z] = next;
      }
      if (
        rows.length <= max &&
        rows.every((v) => ctx.measureText(v).width <= w)
      )
        break;
    }
    if (rows.length > max)
      rows = [...rows.slice(0, max - 1), rows.slice(max - 1).join(" ")];
    rows.forEach((v, k) => {
      ctx.fillStyle = color;
      ctx.fillText(v, x, y + size * (1 + k * 1.1), w);
    });
  }
  rect(0, 0, 1080, 1920, 0, "white");

  if (logo.naturalWidth) ctx.drawImage(logo, 52, 21, 326, 107);
  txt(data.labels.period, 666, 88, 30, purple, 700, 360);
  rect(35, 148, 1010, 302, 48, purple);
  ctx.save();
  ctx.clip();
  ctx.lineWidth = 19;
  for (let k = 0; k < 8; k++) {
    ctx.beginPath();
    ctx.arc(1036, 163, 36 + k * 35, 0, 7);
    ctx.strokeStyle = k % 2 ? "#d1eb49" : "#9e7af2";
    ctx.stroke();
  }
  ctx.restore();
  txt(data.labels.cardTitle, 79, 277, 89, "white", 900, 690);
  txt(data.labels.cardSubtitle, 82, 361, 47, "#e1fa79", 700, 690);
  let count = s.hideBonus ? 4 : 5,
    h = 1080 / count;
  for (let j = 0; j < count; j++) {
    let y = 475 + j * h,
      [col, bg] = palette[j];
    rect(35, y, 1010, h - 14, 38, bg);
    txt(num(j), 72, y + 57, 32, col);
    txt(data.themes[j].toUpperCase(), 150, y + 57, 32, col, 700, 855);
    multi(lines[j].t, 72, y + 70, 936, 3, 41, ink, false);
  }
  txt(
    s.tag.trim() ? data.stem.toUpperCase() : data.labels.fallbackTitle,
    55,
    1615,
    28,
    purple,
  );
  multi(
    s.tag.trim() || data.labels.fallbackText,
    55,
    1640,
    967,
    2,
    54,
    purple,
    true,
  );
  if (city.naturalWidth) ctx.drawImage(city, 0, 1777, 1080, 143);
  return c.toDataURL("image/png");
}
