// Serialized into Chromium by Playwright. All coordinates are CSS pixels (DPR 1).
export async function auditPage(backgroundPNG) {
  const bitmap = await createImageBitmap(new Blob([Uint8Array.fromBase64(backgroundPNG)], { type: 'image/png' }));
  const canvas = document.createElement('canvas');
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(bitmap, 0, 0);
  bitmap.close();
  const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  const rgbAt = (x, y) => {
    const i = 4 * (Math.floor(y) * canvas.width + Math.floor(x));
    return [pixels[i], pixels[i + 1], pixels[i + 2]];
  };
  const colors = new Map();
  function rgba(value) {
    if (!colors.has(value)) {
      // Canvas converts modern CSS color spaces to sRGB. Preserve exact CSS alpha for rgba().
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = value;
      ctx.fillRect(0, 0, 1, 1);
      const c = [...ctx.getImageData(0, 0, 1, 1).data];
      const rgb = value.match(/^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/);
      colors.set(value, rgb ? [+rgb[1], +rgb[2], +rgb[3], +(rgb[4] ?? 1)] : [...c.slice(0, 3), c[3] / 255]);
    }
    return colors.get(value);
  }
  const mix = (front, back, alpha) => back.map((v, i) => v + alpha * (front[i] - v));
  function luminance(rgb) {
    const [r, g, b] = rgb.map(v => v / 255).map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  }
  const round = v => +v.toFixed(3);
  const issues = { overflow: [], clipping: [], overlap: [], offscreen: [], contrast: [] };
  const ellipsis = [], leaves = [], failures = new Map(), styles = new Map();
  let checkedText = 0, minContrast = null, examined = 0;
  const style = el => {
    if (!styles.has(el)) styles.set(el, getComputedStyle(el));
    return styles.get(el);
  };
  // An open dialog covers the page, so only the dialog can be judged.
  const dialog = document.querySelector('#tmSwitchFix:not([hidden])');
  const roots = dialog ? [dialog] : [...document.querySelectorAll('#tmProviderTabBar,#tmProviderWorkspace')];
  const masked = new Set();
  const viewport = { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
  const nonempty = r => r.right > r.left && r.bottom > r.top;
  const intersect = (a, b) => ({
    left: Math.max(a.left, b.left), top: Math.max(a.top, b.top),
    right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom),
  });
  const clipCache = new Map();
  function clipBox(el) {
    if (!el) return viewport;
    if (clipCache.has(el)) return clipCache.get(el);
    const box = { ...clipBox(el.parentElement) };
    const s = style(el);
    if (s.display !== 'inline' && s.display !== 'contents' && (s.overflowX !== 'visible' || s.overflowY !== 'visible')) {
      const r = el.getBoundingClientRect();
      if (s.overflowX !== 'visible') {
        box.left = Math.max(box.left, r.left + el.clientLeft);
        box.right = Math.min(box.right, r.left + el.clientLeft + el.clientWidth);
      }
      if (s.overflowY !== 'visible') {
        box.top = Math.max(box.top, r.top + el.clientTop);
        box.bottom = Math.min(box.bottom, r.top + el.clientTop + el.clientHeight);
      }
    }
    clipCache.set(el, box);
    return box;
  }
  function selector(el) {
    const parts = [];
    for (let node = el; node; node = node.parentElement) {
      if (node.id) { parts.unshift('#' + CSS.escape(node.id)); break; }
      const cls = [...node.classList].find(c => c.startsWith('tm-'));
      let part = node.localName + (cls ? '.' + CSS.escape(cls) : '');
      if (node.parentElement?.childElementCount > 1)
        part += ':nth-child(' + (Array.prototype.indexOf.call(node.parentElement.children, node) + 1) + ')';
      parts.unshift(part);
    }
    return parts.join(' > ');
  }

  // opacity creates a group: paint text over its local surface first, then fade
  // that result with the entire group. Track the backdrop at each such boundary.
  function paint(el) {
    const chain = [];
    for (let node = el; node; node = node.parentElement) chain.push(style(node));
    let surface = [255, 255, 255], alpha = 1;
    const groups = [];
    for (const s of chain.reverse()) {
      if (+s.opacity < 1) {
        groups.push({ opacity: +s.opacity, behind: surface });
        alpha *= +s.opacity;
      }
      const color = rgba(s.backgroundColor);
      surface = mix(color, surface, color[3]);
    }
    return (ink, bg) => {
      // Recover the local surface from Chrome's composited pixel. With no group
      // opacity this is exactly the measured backdrop, even for backdrop-filter.
      let local = bg;
      for (const { opacity, behind } of groups)
        local = local.map((v, i) => (v - (1 - opacity) * behind[i]) / opacity);
      return bg.map((v, i) => Math.min(255, Math.max(0,
        v + alpha * ink[3] * (ink[i] - Math.min(255, Math.max(0, local[i]))))));
    };
  }

  function contrast(el, detail, boxes, placeholder) {
    const s = placeholder ? getComputedStyle(el, '::placeholder') : style(el);
    const color = el instanceof SVGElement ? s.fill : s.webkitTextFillColor || s.color;
    const ink = [...rgba(color)];
    if (placeholder) {
      // Chromium's placeholder color can differ from the inherited text fill.
      if (s.color !== style(el).color) ink.splice(0, 4, ...rgba(s.color));
      ink[3] *= +s.opacity;
    }
    const fontSize = parseFloat(s.fontSize), fontWeight = parseFloat(s.fontWeight);
    const required = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700) ? 3 : 4.5;
    const compose = paint(el);
    let worst;
    for (const r of boxes) {
      const y = (r.top + r.bottom) / 2;
      for (const f of [.15, .5, .85]) {
        const x = r.left + f * (r.right - r.left);
        if (x >= canvas.width || y >= canvas.height) continue;
        const bg = rgbAt(x, y);
        const fg = compose(ink, bg);
        const a = luminance(fg), b = luminance(bg);
        const ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
        if (!worst || ratio < worst.ratio)
          worst = { ratio, fg: fg.map(round), bg, sample: [Math.floor(x), Math.floor(y)] };
      }
    }
    if (!worst) return;
    checkedText++;
    minContrast = Math.min(minContrast ?? Infinity, worst.ratio);
    if (worst.ratio >= required) return;
    const key = detail.selector + '\n' + detail.text;
    if (!failures.has(key) || failures.get(key).ratio > worst.ratio)
      failures.set(key, { ...detail, ...worst, rgba: ink, required, fontSize, fontWeight });
  }

  const doc = document.documentElement;
  const externalOverflow = [];
  if (doc.scrollWidth > innerWidth + 1) {
    const providerCaused = roots.some(r => r.scrollWidth > innerWidth + 1 || r.getBoundingClientRect().right > innerWidth + 1);
    const entry = { selector: 'html', scrollWidth: doc.scrollWidth, clientWidth: innerWidth, providerCaused };
    (providerCaused ? issues.overflow : externalOverflow).push(entry);
  }

  for (const root of roots) for (const el of [root, ...root.querySelectorAll('*')]) {
    // A responsive table may retain its headings for screen readers. Chrome
    // still reports layout boxes for the fully clipped subtree.
    const s = style(el);
    if (masked.has(el.parentElement) || /^inset\(50%\)$/.test(s.clipPath) ||
        /^rect\(0px, 0px, 0px, 0px\)$/.test(s.clip)) {
      masked.add(el);
      continue;
    }
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    examined++;
    const input = el.matches('input:not([type=checkbox]),textarea,select');
    const placeholder = input && !el.value && !!el.placeholder;
    const texts = [...el.childNodes].filter(n => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
    const text = (input ? el.selectedOptions?.[0]?.text || el.value || el.placeholder || '' :
      texts.map(n => n.textContent).join(' ')).replace(/\s+/g, ' ').trim().slice(0, 90);
    let info;
    const describe = () => info ??= { selector: selector(el), text };
    const { clientWidth, clientHeight, scrollWidth, scrollHeight } = el;
    const dx = scrollWidth - clientWidth, dy = scrollHeight - clientHeight;
    const cut = s.textOverflow === 'ellipsis' && s.whiteSpace === 'nowrap' && s.overflowX === 'hidden';
    const allowed = cut && clientWidth >= 24 && el !== root;
    // A timeline that only scrolls sideways (theme 20) keeps its later blocks outside on purpose.
    const strip = el.closest('.tm-sf-starts');
    const sideways = strip && style(strip).overflowY === 'hidden' && /^(auto|scroll)$/.test(style(strip).overflowX);
    if (dx > 1 && !(sideways && el === strip)) {
      const defect = { ...describe(), scrollWidth, clientWidth };
      if (cut && !allowed) defect.tinyEllipsis = true;
      (allowed ? ellipsis : issues.overflow).push(defect);
    }
    const clipX = dx > 2 && !allowed && /^(hidden|clip)$/.test(s.overflowX);
    const clipY = dy > 3 && /^(hidden|clip)$/.test(s.overflowY);
    if ((clipX || clipY) && (text || el.textContent.trim()))
      issues.clipping.push({ ...describe(), x: clipX ? dx : 0, y: clipY ? dy : 0, clientWidth, clientHeight });
    if ((r.right > innerWidth + 1 || r.left < -1) && !(sideways && el !== strip))
      issues.offscreen.push({ ...describe(), left: round(r.left), right: round(r.right), viewportWidth: innerWidth });

    // Geometry above includes laid-out rows below the fold. For paint and collision
    // tests restrict each fragment to its own scroll chain and the screenshot.
    const visible = intersect(r, clipBox(el.parentElement));
    const control = el.matches('button,input,select,textarea,a[href],[role="button"],[role="tab"]');
    if (control && nonempty(visible)) leaves.push({ el, rect: visible, describe });
    if (!text) continue;
    const boxes = [];
    if (input) {
      if (nonempty(visible)) boxes.push(visible);
    } else {
      for (const node of texts) {
        const range = document.createRange();
        range.selectNodeContents(node);
        for (const fragment of range.getClientRects()) {
          const box = intersect(fragment, clipBox(el));
          if (nonempty(box)) boxes.push(box);
        }
      }
    }
    if (boxes.length) contrast(el, describe(), boxes, placeholder);
    if (!control) for (const rect of boxes) leaves.push({ el, rect, describe });
  }

  const seen = new Set();
  leaves.sort((a, b) => a.rect.top - b.rect.top);
  for (let i = 0; i < leaves.length; i++) {
    const a = leaves[i];
    for (let j = i + 1; j < leaves.length; j++) {
      const b = leaves[j];
      if (b.rect.top >= a.rect.bottom - 4) break;
      const box = intersect(a.rect, b.rect);
      const width = box.right - box.left, height = box.bottom - box.top;
      if (width <= 4 || height <= 4 || width * height <= 20) continue;
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const key = [a.describe().selector, b.describe().selector].sort().join('\n');
      if (seen.has(key)) continue;
      seen.add(key);
      issues.overlap.push({ ...a.describe(), other: b.describe(), width: round(width), height: round(height),
        area: round(width * height) });
    }
  }
  issues.contrast = [...failures.values()].sort((a, b) => a.ratio - b.ratio);
  return { examined, checkedText, minContrast, issues, ellipsis, externalOverflow };
}
