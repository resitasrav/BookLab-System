/* TURKCE ARAMA: mini bilim insani maskotu, kosede sabit, serbest mod, boyut portali, patlama ve eglence */
(function () {
    const STORAGE_KEY = 'booklab_scientist_mode';
    const POS_KEY = 'booklab_scientist_pos';
    const SEEN_KEY = 'booklab_scientist_seen';
    const VALID_MODES = ['off', 'corner', 'free'];

    const LIQUID_COLORS = ['#14b8a6', '#3b82f6', '#ec4899', '#f59e0b', '#8b5cf6', '#22c55e', '#ef4444'];
    const FALLBACK_QUIPS = [
        'Hop, buradayım!',
        'Karıştır karıştır… menemen!',
        'Afiyet olsun!',
        'Boom! Planlıydı!',
        'Boyut değiştirdim!',
    ];
    const MIX_QUIPS = ['Karıştır karıştır…', 'Bir damla daha…', 'Fokurduyor…', 'Hazır mıyız?'];

    let deck = [];
    let deckIndex = 0;
    let mode = 'off';
    let stageEl = null;
    let actorEl = null;
    let speechEl = null;
    let liquidEl = null;
    let loopTimer = null;
    let speechTimer = null;
    let busy = false;
    let currentX = 18;
    let currentY = 0;

    function pick(arr) {
        return arr[Math.floor(Math.random() * arr.length)];
    }

    function readMode() {
        try {
            const val = localStorage.getItem(STORAGE_KEY);
            return VALID_MODES.includes(val) ? val : 'off';
        } catch (e) {
            return 'off';
        }
    }

    function saveMode(nextMode) {
        try {
            localStorage.setItem(STORAGE_KEY, nextMode);
        } catch (e) {}
    }

    function readSeenSet() {
        try {
            return new Set(JSON.parse(sessionStorage.getItem(SEEN_KEY) || '[]'));
        } catch (e) {
            return new Set();
        }
    }

    function markSeen(text) {
        try {
            const arr = JSON.parse(sessionStorage.getItem(SEEN_KEY) || '[]');
            arr.push(text);
            const trimmed = arr.length > 18 ? arr.slice(-18) : arr;
            sessionStorage.setItem(SEEN_KEY, JSON.stringify(trimmed));
        } catch (e) {}
    }

    function refillDeck() {
        const src = (Array.isArray(window.BOOKLAB_SCIENTIST_CATALOG) && window.BOOKLAB_SCIENTIST_CATALOG.length)
            ? window.BOOKLAB_SCIENTIST_CATALOG.map(x => (typeof x === 'string' ? x : (x && x.text ? x.text : '')))
            : FALLBACK_QUIPS;
        const seen = readSeenSet();
        let pool = src.filter(t => t && !seen.has(t));
        if (!pool.length) {
            try { sessionStorage.removeItem(SEEN_KEY); } catch (e) {}
            pool = src.filter(Boolean);
        }
        deck = pool.slice();
        for (let i = deck.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            const tmp = deck[i];
            deck[i] = deck[j];
            deck[j] = tmp;
        }
        deckIndex = 0;
    }

    function nextQuip() {
        if (!deck.length || deckIndex >= deck.length) refillDeck();
        const line = deck[deckIndex++];
        if (line) markSeen(line);
        return line || 'Hop!';
    }

    function saveLastPosition(x, y) {
        try {
            sessionStorage.setItem(POS_KEY, JSON.stringify({ x: Math.round(x), y: Math.round(y) }));
        } catch (e) {}
    }

    function readLastPosition() {
        try {
            const raw = sessionStorage.getItem(POS_KEY);
            if (!raw) return null;
            const parsed = JSON.parse(raw);
            return (typeof parsed.x === 'number' && typeof parsed.y === 'number') ? parsed : null;
        } catch (e) {
            return null;
        }
    }

    function syncMenuButtons() {
        document.querySelectorAll('[data-sci-mode]').forEach(btn => {
            btn.classList.toggle('active', btn.getAttribute('data-sci-mode') === mode);
        });
    }

    function scientistSvgMarkup() {
        return `
        <svg class="sci-svg" viewBox="0 0 64 76" width="64" height="76" aria-hidden="true">
            <ellipse cx="30" cy="72" rx="16" ry="3.2" fill="rgba(15,23,42,0.18)"/>
            <rect x="20" y="64" width="8" height="6" rx="3" fill="#1e293b"/>
            <rect x="33" y="64" width="8" height="6" rx="3" fill="#1e293b"/>
            <rect x="22" y="57" width="6" height="9" rx="2" fill="#334155"/>
            <rect x="33" y="57" width="6" height="9" rx="2" fill="#334155"/>
            <path d="M17 37 C17 33 21 31 30 31 C39 31 43 33 43 37 L45 60 C45 62 43 63 41 63 L19 63 C17 63 15 62 15 60 Z"
                  fill="#ffffff" stroke="#334155" stroke-width="1.8"/>
            <path d="M26 32 L30 41 L34 32" fill="#e2e8f0" stroke="#334155" stroke-width="1.3"/>
            <polygon points="28.5,35 31.5,35 30.8,44 29.2,44" fill="#0ea5e9"/>
            <rect x="20" y="47" width="7" height="7" rx="1.5" fill="#f1f5f9" stroke="#64748b" stroke-width="1"/>
            <line x1="22.5" y1="44" x2="22.5" y2="48" stroke="#ef4444" stroke-width="1.6" stroke-linecap="round"/>
            <circle cx="30" cy="22" r="11.5" fill="#fed7aa" stroke="#334155" stroke-width="1.8"/>
            <g class="sci-hair-normal">
                <path d="M18 20 C17 11 24 7 31 8 C38 8 43 12 42 20 C39 15 35 13 30 13 C25 13 21 15 18 20 Z"
                      fill="#e2e8f0" stroke="#475569" stroke-width="1.4"/>
                <path d="M22 10 Q25 4 29 9 M31 8 Q36 3 38 10" fill="none" stroke="#475569" stroke-width="1.5" stroke-linecap="round"/>
            </g>
            <g class="sci-hair-shocked">
                <path d="M17 19 L12 10 L21 13 L21 3 L28 10 L33 2 L36 11 L45 5 L42 15 L49 14 L42 20 Z"
                      fill="#cbd5e1" stroke="#334155" stroke-width="1.4" stroke-linejoin="round"/>
            </g>
            <g class="sci-sparks" stroke="#f59e0b" stroke-width="1.8" stroke-linecap="round">
                <line x1="8" y1="8" x2="12" y2="11"/>
                <line x1="51" y1="7" x2="47" y2="11"/>
                <line x1="30" y1="0" x2="30" y2="4"/>
            </g>
            <line x1="18.5" y1="22" x2="41.5" y2="22" stroke="#1e293b" stroke-width="2"/>
            <rect x="20.5" y="18.5" width="9" height="7" rx="3" fill="#bae6fd" stroke="#1e293b" stroke-width="1.6"/>
            <rect x="31" y="18.5" width="9" height="7" rx="3" fill="#bae6fd" stroke="#1e293b" stroke-width="1.6"/>
            <g class="sci-eyes">
                <circle cx="25" cy="22" r="1.7" fill="#0f172a"/>
                <circle cx="35.5" cy="22" r="1.7" fill="#0f172a"/>
                <circle cx="25.6" cy="21.3" r="0.55" fill="#ffffff"/>
                <circle cx="36.1" cy="21.3" r="0.55" fill="#ffffff"/>
            </g>
            <path class="sci-mouth-normal" d="M26.5 28 Q30 31 33.5 28" fill="none" stroke="#7c2d12" stroke-width="1.5" stroke-linecap="round"/>
            <circle class="sci-mouth-shocked" cx="30" cy="29" r="2.2" fill="#7c2d12"/>
            <path d="M17 40 Q12 46 16 51" fill="none" stroke="#334155" stroke-width="2.2" stroke-linecap="round"/>
            <g class="sci-flask-group">
                <path d="M43 40 Q49 44 48 48" fill="none" stroke="#334155" stroke-width="2.2" stroke-linecap="round"/>
                <path d="M46 37 L52 37 L51 42 L57 52 C58 54 57 56 55 56 L43 56 C41 56 40 54 41 52 L47 42 Z"
                      fill="rgba(224,242,254,0.88)" stroke="#334155" stroke-width="1.5" stroke-linejoin="round"/>
                <path class="sci-liquid" d="M44.5 48 L53.5 48 L56 52.5 C56.6 53.7 56 54.8 54.6 54.8 L43.4 54.8 C42 54.8 41.4 53.7 42 52.5 Z"
                      fill="#14b8a6"/>
                <circle cx="48" cy="51.5" r="1.1" fill="#ffffff" opacity="0.8"/>
                <circle cx="51.5" cy="50" r="0.9" fill="#ffffff" opacity="0.8"/>
            </g>
        </svg>`;
    }

    function cornerPosition() {
        return {
            x: 16,
            y: Math.max(80, window.innerHeight - 92),
        };
    }

    function mountStage(initialPos) {
        if (stageEl) return;
        stageEl = document.createElement('div');
        stageEl.className = 'sci-stage';
        stageEl.setAttribute('aria-hidden', 'true');

        actorEl = document.createElement('div');
        actorEl.className = 'sci-actor idle instant';
        actorEl.title = 'Bilim İnsanı — Deney için tıkla!';

        speechEl = document.createElement('div');
        speechEl.className = 'sci-speech';

        const inner = document.createElement('div');
        inner.className = 'sci-actor-inner';
        inner.innerHTML = scientistSvgMarkup();

        actorEl.appendChild(speechEl);
        actorEl.appendChild(inner);
        stageEl.appendChild(actorEl);
        document.body.appendChild(stageEl);

        liquidEl = actorEl.querySelector('.sci-liquid');

        const pos = initialPos || cornerPosition();
        setPosition(pos.x, pos.y, true);

        actorEl.addEventListener('click', function () {
            if (busy) return;
            if (mode === 'corner') {
                runCornerReaction();
            } else if (mode === 'free') {
                runExperimentAtCurrent(null);
            }
        });
    }

    function unmountStage() {
        clearTimers();
        busy = false;
        if (stageEl) {
            stageEl.remove();
            stageEl = null;
            actorEl = null;
            speechEl = null;
            liquidEl = null;
        }
    }

    function clearTimers() {
        if (loopTimer) { clearTimeout(loopTimer); loopTimer = null; }
        if (speechTimer) { clearTimeout(speechTimer); speechTimer = null; }
    }

    function setPosition(x, y, instant) {
        if (!actorEl) return;
        const clampedX = Math.max(10, Math.min(window.innerWidth - 78, x));
        const clampedY = Math.max(72, Math.min(window.innerHeight - 86, y));

        if (!instant) {
            actorEl.classList.toggle('facing-left', clampedX < currentX);
        } else {
            actorEl.classList.remove('facing-left');
        }

        actorEl.classList.toggle('instant', !!instant);
        currentX = clampedX;
        currentY = clampedY;
        actorEl.style.left = clampedX + 'px';
        actorEl.style.top = clampedY + 'px';
        if (mode === 'free') saveLastPosition(clampedX, clampedY);
    }

    function setState(cls) {
        if (!actorEl) return;
        actorEl.classList.remove('idle', 'walking', 'mixing', 'shocked', 'warping', 'portal-in', 'flying');
        if (cls) actorEl.classList.add(cls);
    }

    function say(text, ms) {
        if (!speechEl) return;
        if (speechTimer) clearTimeout(speechTimer);

        speechEl.classList.remove('align-left', 'align-right');
        if (currentX < 135) speechEl.classList.add('align-left');
        else if (currentX > window.innerWidth - 195) speechEl.classList.add('align-right');

        speechEl.textContent = String(text || '');
        speechEl.classList.add('show');
        speechTimer = setTimeout(() => {
            if (speechEl) speechEl.classList.remove('show');
        }, ms || 2600);
    }

    function flaskOrigin() {
        const leftFacing = actorEl && actorEl.classList.contains('facing-left');
        return {
            x: currentX + (leftFacing ? 14 : 50),
            y: currentY + 46,
        };
    }

    /* ── ZENGİN GÖRSEL EFEKT YARDIMCILARI ───────────────────── */
    function spawnParticles(cx, cy, count, palette, spread, gravity, duration) {
        if (!stageEl) return;
        for (let i = 0; i < count; i++) {
            const p = document.createElement('span');
            p.className = 'sci-particle';
            const size = 4 + Math.random() * 9;
            p.style.width = size + 'px';
            p.style.height = size + 'px';
            p.style.left = cx + 'px';
            p.style.top = cy + 'px';
            p.style.background = pick(palette);
            stageEl.appendChild(p);

            const angle = Math.random() * Math.PI * 2;
            const dist = spread * (0.3 + Math.random() * 0.9);
            const dx = Math.cos(angle) * dist;
            const dy = Math.sin(angle) * dist + gravity;

            const anim = p.animate([
                { transform: 'translate(-50%, -50%) scale(1)', opacity: 1 },
                { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(0.12)`, opacity: 0 },
            ], {
                duration: duration * (0.7 + Math.random() * 0.5),
                easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
                fill: 'forwards',
            });
            anim.onfinish = () => p.remove();
        }
    }

    function spawnSmokePuffs(cx, cy, count) {
        if (!stageEl) return;
        for (let i = 0; i < count; i++) {
            const s = document.createElement('span');
            s.className = 'sci-smoke';
            const size = 18 + Math.random() * 26;
            s.style.width = size + 'px';
            s.style.height = size + 'px';
            s.style.left = (cx + (Math.random() - 0.5) * 26) + 'px';
            s.style.top = (cy + (Math.random() - 0.5) * 18) + 'px';
            stageEl.appendChild(s);

            const dx = (Math.random() - 0.5) * 65;
            const dy = -40 - Math.random() * 65;
            const anim = s.animate([
                { transform: 'translate(-50%, -50%) scale(0.35)', opacity: 0.85 },
                { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(1.65)`, opacity: 0 },
            ], {
                duration: 1050 + Math.random() * 450,
                easing: 'ease-out',
                fill: 'forwards',
            });
            anim.onfinish = () => s.remove();
        }
    }

    function spawnGlossyBubbles(cx, cy, count, tint) {
        if (!stageEl) return;
        for (let i = 0; i < count; i++) {
            const b = document.createElement('span');
            b.className = 'sci-bubble';
            const size = 8 + Math.random() * 14;
            b.style.width = size + 'px';
            b.style.height = size + 'px';
            b.style.left = (cx + (Math.random() - 0.5) * 20) + 'px';
            b.style.top = cy + 'px';
            b.style.background = tint || 'rgba(56, 189, 248, 0.25)';
            stageEl.appendChild(b);

            const sway = (Math.random() - 0.5) * 64;
            const rise = -75 - Math.random() * 75;
            const anim = b.animate([
                { transform: 'translate(-50%, -50%) scale(0.4)', opacity: 0.95 },
                { transform: `translate(calc(-50% + ${sway * 0.5}px), calc(-50% + ${rise * 0.55}px)) scale(1.05)`, opacity: 0.9 },
                { transform: `translate(calc(-50% + ${sway}px), calc(-50% + ${rise}px)) scale(1.25)`, opacity: 0 },
            ], {
                duration: 1100 + Math.random() * 550,
                easing: 'ease-out',
                fill: 'forwards',
            });
            anim.onfinish = () => b.remove();
        }
    }

    function spawnLightning(cx, cy) {
        if (!stageEl) return;
        for (let i = 0; i < 3; i++) {
            const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
            svg.setAttribute('viewBox', '0 0 40 60');
            svg.setAttribute('width', '34');
            svg.setAttribute('height', '52');
            svg.classList.add('sci-bolt');
            svg.style.left = (cx + (Math.random() - 0.5) * 46) + 'px';
            svg.style.top = (cy + (Math.random() - 0.5) * 34) + 'px';
            svg.style.rotate = ((Math.random() - 0.5) * 90) + 'deg';
            svg.innerHTML = '<polyline points="22,2 8,28 21,28 14,58 34,24 21,24 28,2" fill="#fef08a" stroke="#38bdf8" stroke-width="2" stroke-linejoin="round"/>';
            stageEl.appendChild(svg);
            setTimeout(() => svg.remove(), 520);
        }
    }

    function spawnShockwave(cx, cy, variant) {
        if (!stageEl) return;
        const el = document.createElement('div');
        el.className = 'sci-shockwave' + (variant ? (' ' + variant) : '');
        el.style.left = cx + 'px';
        el.style.top = cy + 'px';
        stageEl.appendChild(el);
        setTimeout(() => el.remove(), 680);
    }

    function spawnFlash(cx, cy) {
        if (!stageEl) return;
        const el = document.createElement('div');
        el.className = 'sci-flash';
        el.style.left = cx + 'px';
        el.style.top = cy + 'px';
        stageEl.appendChild(el);
        setTimeout(() => el.remove(), 460);
    }

    function spawnVortex(cx, cy) {
        if (!stageEl) return;
        const el = document.createElement('div');
        el.className = 'sci-vortex';
        el.style.left = cx + 'px';
        el.style.top = cy + 'px';
        stageEl.appendChild(el);
        setTimeout(() => el.remove(), 900);
    }

    function spawnQuantumBeam(x1, y1, x2, y2) {
        if (!stageEl) return;
        const dx = x2 - x1;
        const dy = y2 - y1;
        const len = Math.hypot(dx, dy);
        if (len < 30) return;
        const angle = Math.atan2(dy, dx) * (180 / Math.PI);
        const beam = document.createElement('div');
        beam.className = 'sci-quantum-beam';
        beam.style.left = x1 + 'px';
        beam.style.top = y1 + 'px';
        beam.style.width = len + 'px';
        beam.style.setProperty('--beam-rot', `rotate(${angle}deg)`);
        stageEl.appendChild(beam);
        setTimeout(() => beam.remove(), 520);
    }

    function spawnBoomLabel(cx, cy, label, variant) {
        if (!stageEl) return;
        const el = document.createElement('div');
        el.className = 'sci-boom-text' + (variant ? (' ' + variant) : '');
        el.textContent = label;
        el.style.left = cx + 'px';
        el.style.top = (cy - 12) + 'px';
        stageEl.appendChild(el);
        setTimeout(() => el.remove(), 1000);
    }

    function spawnScorch(cx, cy) {
        if (!stageEl) return;
        const el = document.createElement('div');
        el.className = 'sci-scorch';
        el.style.left = cx + 'px';
        el.style.top = cy + 'px';
        stageEl.appendChild(el);
        setTimeout(() => el.remove(), 3500);
    }

    function joltElement(el) {
        if (!el) return;
        el.classList.remove('sci-card-jolt');
        void el.offsetWidth;
        el.classList.add('sci-card-jolt');
        setTimeout(() => el.classList.remove('sci-card-jolt'), 320);
    }

    function portalArriveAt(dest, label) {
        if (!actorEl) return;
        setPosition(dest.x, dest.y, true);
        setState('portal-in');
        spawnVortex(currentX + 32, currentY + 46);
        spawnShockwave(currentX + 32, currentY + 46, 'plasma');
        spawnParticles(currentX + 32, currentY + 44, 20, ['#38bdf8', '#a855f7', '#ec4899', '#facc15', '#ffffff'], 62, -10, 800);
        if (label) spawnBoomLabel(currentX + 32, currentY + 12, label, 'quantum');
    }

    /* Köşede sabit modda eğlenceli mini tepki */
    function runCornerReaction() {
        busy = true;
        const color = pick(LIQUID_COLORS);
        if (liquidEl) liquidEl.setAttribute('fill', color);
        setState('mixing');

        const o = flaskOrigin();
        const roll = Math.random();
        if (roll < 0.35) {
            spawnGlossyBubbles(o.x, o.y - 6, 12, 'rgba(56,189,248,0.28)');
            spawnBoomLabel(o.x, o.y - 10, 'FOKUR!', 'bubble');
        } else if (roll < 0.68) {
            spawnParticles(o.x, o.y - 6, 14, ['#f59e0b', '#ef4444', '#22c55e', '#fef08a'], 40, -30, 820);
            spawnSmokePuffs(o.x, o.y - 8, 4);
            spawnBoomLabel(o.x, o.y - 10, 'CIZZZ!', 'menemen');
        } else {
            spawnLightning(o.x, o.y - 6);
            spawnBoomLabel(o.x, o.y - 10, 'ZAP!', 'quantum');
        }
        say(nextQuip(), 2600);

        setTimeout(() => {
            setState('idle');
            busy = false;
        }, 1150);
    }

    function pickRandomTarget() {
        const candidates = Array.from(document.querySelectorAll('.card, .hero-panel, .page-heading')).filter(el => {
            const rect = el.getBoundingClientRect();
            return (
                rect.width > 120 &&
                rect.height > 40 &&
                rect.top >= 78 &&
                rect.top <= window.innerHeight - 105 &&
                rect.left >= 10 &&
                rect.right <= window.innerWidth - 10
            );
        });

        if (candidates.length && Math.random() < 0.72) {
            const target = pick(candidates);
            const r = target.getBoundingClientRect();
            const preferRight = Math.random() < 0.5;
            const x = preferRight ? (r.right - 74) : (r.left + 12);
            const y = Math.max(76, Math.min(window.innerHeight - 90, r.top - 48));
            return { x, y, el: target };
        }

        return {
            x: 24 + Math.random() * Math.max(40, window.innerWidth - 110),
            y: 90 + Math.random() * Math.max(60, window.innerHeight - 190),
            el: null,
        };
    }

    function runExperimentAtCurrent(targetEl) {
        if (!actorEl || mode !== 'free') return;
        busy = true;

        const nextColor = pick(LIQUID_COLORS);
        if (liquidEl) liquidEl.setAttribute('fill', nextColor);

        setState('mixing');
        say(pick(MIX_QUIPS), 1050);

        const o0 = flaskOrigin();
        spawnGlossyBubbles(o0.x, o0.y - 8, 5, 'rgba(255,255,255,0.3)');

        setTimeout(() => {
            if (!actorEl || mode !== 'free') { busy = false; return; }
            const o = flaskOrigin();
            const roll = Math.random();

            if (roll < 0.28) {
                /* 1. SÜPER PATLAMA (Flaş + Şok Dalgası + Duman + İs + Kıvılcım) */
                setState('shocked');
                spawnFlash(o.x, o.y);
                spawnShockwave(o.x, o.y);
                spawnScorch(o.x, o.y);
                spawnSmokePuffs(o.x, o.y - 6, 7);
                spawnParticles(o.x, o.y, 28, ['#ef4444', '#f97316', '#facc15', '#ffffff', '#475569'], 82, 16, 950);
                spawnBoomLabel(o.x, o.y, pick(['BOOM!', 'BUM!', 'PÖF!']));
                joltElement(targetEl);
                say(pick(['Boom! Planlıydı!', 'Pöf! Fazla kaçtı!', 'Kimse görmediyse sorun yok!', nextQuip()]), 2700);
            } else if (roll < 0.50) {
                /* 2. BOYUTLAR ARASI KUANTUM PORTALI (Girdap + Işık Hüzmesi + Yeni Konum) */
                const fromX = currentX + 32;
                const fromY = currentY + 46;
                const dest = pickRandomTarget();
                setState('warping');
                spawnVortex(fromX, fromY);
                spawnParticles(fromX, fromY, 16, ['#38bdf8', '#a855f7', '#ec4899'], 50, 0, 600);
                spawnBoomLabel(fromX, currentY + 12, pick(['KUANTUM!', 'BOYUT ATLA!', 'VUUUŞ!']), 'quantum');

                setTimeout(() => {
                    if (!actorEl || mode !== 'free') return;
                    spawnQuantumBeam(fromX, fromY, dest.x + 32, dest.y + 46);
                    portalArriveAt(dest, 'HOP!');
                    say(pick(['Boyut değiştirdim!', 'Hop, buradayım!', 'Kuantum sıçrama!', nextQuip()]), 2700);
                }, 380);
            } else if (roll < 0.66) {
                /* 3. MENEMEN / SICAK KARIŞIM DENEYİ */
                setState('mixing');
                if (liquidEl) liquidEl.setAttribute('fill', '#f59e0b');
                spawnSmokePuffs(o.x, o.y - 10, 6);
                spawnParticles(o.x, o.y - 4, 22, ['#ef4444', '#facc15', '#22c55e', '#f97316'], 58, -32, 950);
                spawnBoomLabel(o.x, o.y, 'AFİYET!', 'menemen');
                say(pick(['Karıştır karıştır… menemen!', 'Afiyet olsun!', 'Sıcak sıcak deney!']), 2700);
            } else if (roll < 0.80) {
                /* 4. PARLAK KÖPÜK PARTİSİ */
                setState('idle');
                spawnGlossyBubbles(o.x, o.y - 8, 18, 'rgba(34, 211, 238, 0.3)');
                spawnParticles(o.x, o.y - 6, 14, [nextColor, '#67e8f9', '#a7f3d0', '#ffffff'], 48, -58, 1100);
                spawnBoomLabel(o.x, o.y, 'KÖPÜK!', 'bubble');
                say(pick(['Köpük partisi!', 'Fokur fokur!', nextQuip()]), 2600);
            } else if (roll < 0.92) {
                /* 5. ELEKTRİK / PLAZMA ŞOKU (Şimşek SVG + Şok Dalgası) */
                setState('shocked');
                spawnShockwave(o.x, o.y, 'plasma');
                spawnLightning(o.x, o.y);
                spawnParticles(o.x, o.y, 24, ['#38bdf8', '#a855f7', '#fef08a', '#ffffff'], 72, -8, 780);
                spawnBoomLabel(o.x, o.y, pick(['ZAP!', 'CIZZ!']), 'quantum');
                joltElement(targetEl);
                say(pick(['Cızz! Saçlarım dikildi!', 'Statik %100!', nextQuip()]), 2600);
            } else {
                /* 6. MİNİ ROKET / YERÇEKİMİ KAYBI */
                const dest = pickRandomTarget();
                setState('flying');
                spawnBoomLabel(currentX + 32, currentY + 12, 'UÇTUM!');
                spawnParticles(currentX + 32, currentY + 68, 18, ['#f97316', '#facc15', '#ef4444', '#ffffff'], 42, 38, 750);
                spawnSmokePuffs(currentX + 32, currentY + 68, 5);
                setPosition(dest.x, dest.y, false);
                say(pick(['Uçuşa geçtik!', 'Yerçekimi kapandı!', nextQuip()]), 2700);
            }

            setTimeout(() => {
                if (actorEl) setState('idle');
                busy = false;
                scheduleNext();
            }, 2500);
        }, 1050);
    }

    function scheduleNext() {
        if (loopTimer) clearTimeout(loopTimer);
        if (mode === 'off') return;

        if (mode === 'corner') {
            loopTimer = setTimeout(() => {
                if (mode !== 'corner' || document.hidden || busy) {
                    scheduleNext();
                    return;
                }
                const o = flaskOrigin();
                const color = pick(LIQUID_COLORS);
                if (liquidEl) liquidEl.setAttribute('fill', color);
                spawnGlossyBubbles(o.x, o.y - 8, 6, 'rgba(56, 189, 248, 0.28)');
                say(nextQuip(), 2800);
                scheduleNext();
            }, 9000 + Math.random() * 4500);
            return;
        }

        if (mode === 'free') {
            loopTimer = setTimeout(() => {
                if (mode !== 'free' || document.hidden || busy) {
                    scheduleNext();
                    return;
                }
                busy = true;
                const dest = pickRandomTarget();
                setState('walking');
                setPosition(dest.x, dest.y, false);

                setTimeout(() => {
                    if (mode !== 'free') { busy = false; return; }
                    runExperimentAtCurrent(dest.el);
                }, 1100);
            }, 3800 + Math.random() * 3500);
        }
    }

    function applyMode(nextMode, announce) {
        if (!VALID_MODES.includes(nextMode)) nextMode = 'off';
        mode = nextMode;
        saveMode(mode);
        syncMenuButtons();

        if (mode === 'off') {
            unmountStage();
            return;
        }

        clearTimers();
        busy = false;

        if (mode === 'corner') {
            mountStage(cornerPosition());
            const pos = cornerPosition();
            if (announce) {
                setState('walking');
                setPosition(pos.x, pos.y, false);
                setTimeout(() => {
                    if (mode === 'corner' && actorEl) {
                        setState('idle');
                        say('Köşedeyim, tıkla eğlenelim!', 2600);
                    }
                }, 1050);
            } else {
                portalArriveAt(pos, null);
                setTimeout(() => {
                    if (mode === 'corner' && actorEl) setState('idle');
                }, 580);
            }
            scheduleNext();
        } else if (mode === 'free') {
            const firstDest = pickRandomTarget();
            const alreadyMounted = !!stageEl;

            if (!alreadyMounted) {
                /* Sayfa yenilendiğinde / geçişte doğrudan boyut portalıyla fırlayıp gelir */
                const prev = readLastPosition();
                let startDest = firstDest;
                if (prev && Math.hypot(firstDest.x - prev.x, firstDest.y - prev.y) < 120) {
                    startDest = pickRandomTarget();
                }
                mountStage(startDest);
                busy = true;
                portalArriveAt(startDest, announce ? 'HOP!' : 'KUANTUM!');
                say(announce ? 'Serbest kaldım! Hop!' : pick(['Hop, geldim!', 'Boyut atladım!', 'Kuantum sıçrama!']), 2200);
                setTimeout(() => {
                    if (mode !== 'free' || !actorEl) { busy = false; return; }
                    const nextTarget = pickRandomTarget();
                    setState('walking');
                    setPosition(nextTarget.x, nextTarget.y, false);
                    setTimeout(() => {
                        if (mode === 'free') runExperimentAtCurrent(nextTarget.el);
                    }, 1100);
                }, 850);
            } else {
                /* Köşeden Serbest moda geçiş: kendi bulunduğu yerden portal açıp sıçrar */
                const fromX = currentX + 32;
                const fromY = currentY + 46;
                busy = true;
                setState('warping');
                spawnVortex(fromX, fromY);
                spawnBoomLabel(fromX, currentY + 12, 'KUANTUM!', 'quantum');
                setTimeout(() => {
                    if (mode !== 'free' || !actorEl) { busy = false; return; }
                    spawnQuantumBeam(fromX, fromY, firstDest.x + 32, firstDest.y + 46);
                    portalArriveAt(firstDest, 'HOP!');
                    say('Serbest kaldım! Deney vakti!', 2200);
                    setTimeout(() => {
                        if (mode !== 'free' || !actorEl) { busy = false; return; }
                        runExperimentAtCurrent(firstDest.el);
                    }, 900);
                }, 360);
            }
        }
    }

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-sci-mode]').forEach(btn => {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                applyMode(btn.getAttribute('data-sci-mode'), true);
            });
        });

        mode = readMode();
        syncMenuButtons();
        if (mode !== 'off') {
            applyMode(mode, false);
        }
    });

    window.addEventListener('resize', function () {
        if (!actorEl || mode === 'off') return;
        if (mode === 'corner') {
            const pos = cornerPosition();
            setPosition(pos.x, pos.y, true);
        } else {
            setPosition(currentX, currentY, true);
        }
    });
})();
