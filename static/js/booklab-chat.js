/* TURKCE ARAMA: anlik sohbet, yonetici mesaji bildirimleri, delta polling */
(function () {
    const drawerEl = document.getElementById('booklabCommDrawer');
    if (!drawerEl) return;

    const urls = {
        sohbet: drawerEl.dataset.sohbetUrl,
        gonder: drawerEl.dataset.sohbetGonderUrl,
        silBase: drawerEl.dataset.sohbetSilBase,
        mesajlarim: drawerEl.dataset.mesajlarimUrl,
        okundu: drawerEl.dataset.mesajOkunduUrl,
    };

    const navBadge = document.getElementById('booklabCommNavBadge');
    const onlineEl = document.getElementById('booklabOnlineCount');
    const chatFeed = document.getElementById('booklabChatFeed');
    const chatForm = document.getElementById('booklabChatForm');
    const chatInput = document.getElementById('booklabChatInput');
    const chatError = document.getElementById('booklabChatError');
    const chatTabBadge = document.getElementById('booklabChatTabBadge');
    const inboxTabBadge = document.getElementById('booklabInboxTabBadge');
    const inboxFeed = document.getElementById('booklabInboxFeed');
    const markAllBtn = document.getElementById('booklabMarkAllReadBtn');
    const direktToast = document.getElementById('booklabDirektToast');
    const direktToastTitle = document.getElementById('booklabDirektToastTitle');
    const direktToastBody = document.getElementById('booklabDirektToastBody');

    const tabBtns = document.querySelectorAll('[data-comm-tab]');
    const panes = {
        sohbet: document.getElementById('booklabPaneSohbet'),
        mesajlar: document.getElementById('booklabPaneMesajlar'),
    };

    let aktifSekme = 'sohbet';
    let drawerAcik = false;
    let sonSohbetId = 0;
    let ilkYuklemeTamam = false;
    let okunmamisSohbet = 0;
    let okunmamisDirekt = 0;
    let pollTimer = null;
    const renderEdilenIdler = new Set();

    function getCsrfToken() {
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    function rozetleriGuncelle() {
        const toplam = okunmamisDirekt + okunmamisSohbet;
        if (navBadge) {
            navBadge.textContent = toplam > 99 ? '99+' : String(toplam);
            navBadge.classList.toggle('d-none', toplam <= 0);
        }
        if (chatTabBadge) {
            chatTabBadge.textContent = String(okunmamisSohbet);
            chatTabBadge.classList.toggle('d-none', okunmamisSohbet <= 0);
        }
        if (inboxTabBadge) {
            inboxTabBadge.textContent = String(okunmamisDirekt);
            inboxTabBadge.classList.toggle('d-none', okunmamisDirekt <= 0);
        }
    }

    function sekmeDegistir(hedef) {
        aktifSekme = hedef;
        tabBtns.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.commTab === hedef);
        });
        Object.keys(panes).forEach(k => {
            if (panes[k]) panes[k].classList.toggle('d-none', k !== hedef);
        });

        if (hedef === 'sohbet') {
            okunmamisSohbet = 0;
            rozetleriGuncelle();
            sohbetAl(false);
        } else {
            mesajlarimiYukle();
        }
    }

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => sekmeDegistir(btn.dataset.commTab));
    });

    function sohbetSatiriOlustur(m) {
        const row = document.createElement('div');
        row.className = 'booklab-chat-row' + (m.benim ? ' mine' : '');
        row.dataset.msgId = String(m.id);

        const meta = document.createElement('div');
        meta.className = 'booklab-chat-meta';

        const nameSpan = document.createElement('span');
        nameSpan.className = 'fw-semibold';
        nameSpan.textContent = m.benim ? 'Siz' : m.gonderen_ad;
        meta.appendChild(nameSpan);

        if (m.gonderen_staff) {
            const staffTag = document.createElement('span');
            staffTag.className = 'booklab-chat-staff-tag';
            staffTag.textContent = 'Yönetici';
            meta.appendChild(staffTag);
        }

        const timeSpan = document.createElement('span');
        timeSpan.textContent = m.saat;
        meta.appendChild(timeSpan);

        if (m.silebilir) {
            const delBtn = document.createElement('button');
            delBtn.type = 'button';
            delBtn.className = 'booklab-chat-del-btn';
            delBtn.title = 'Mesajı sil';
            delBtn.innerHTML = '<i class="bi bi-trash3"></i>';
            delBtn.addEventListener('click', () => sohbetMesajSil(m.id, row));
            meta.appendChild(delBtn);
        }

        const bubble = document.createElement('div');
        bubble.className = 'booklab-chat-bubble';
        bubble.textContent = m.icerik;

        row.appendChild(meta);
        row.appendChild(bubble);
        return row;
    }

    function bosSohbetGoster() {
        if (!chatFeed || chatFeed.children.length > 0) return;
        const empty = document.createElement('div');
        empty.className = 'text-center text-muted small my-auto py-4 booklab-chat-empty';
        empty.innerHTML = '<i class="bi bi-chat-dots fs-3 d-block mb-2 opacity-50"></i>Henüz mesaj yok. Laboratuvar hakkında ilk bilgiyi siz paylaşın.';
        chatFeed.appendChild(empty);
    }

    function mesajlariEkle(mesajlar, otomatikKaydir) {
        if (!chatFeed || !Array.isArray(mesajlar)) return;
        const bosEl = chatFeed.querySelector('.booklab-chat-empty');
        let yeniEklenen = 0;

        mesajlar.forEach(m => {
            if (renderEdilenIdler.has(m.id)) return;
            if (bosEl) bosEl.remove();
            renderEdilenIdler.add(m.id);
            chatFeed.appendChild(sohbetSatiriOlustur(m));
            if (m.id > sonSohbetId) sonSohbetId = m.id;
            if (ilkYuklemeTamam && !m.benim) yeniEklenen += 1;
        });

        if (!renderEdilenIdler.size) {
            bosSohbetGoster();
        } else if (otomatikKaydir && (yeniEklenen > 0 || !ilkYuklemeTamam)) {
            chatFeed.scrollTop = chatFeed.scrollHeight;
        }

        if (yeniEklenen > 0 && (!drawerAcik || aktifSekme !== 'sohbet')) {
            okunmamisSohbet += yeniEklenen;
        }
    }

    function direktToastKontrol(enYeni) {
        if (!enYeni || !direktToast) return;
        const toastKey = 'booklab_toasted_direkt_id';
        try {
            if (sessionStorage.getItem(toastKey) === String(enYeni.id)) return;
            sessionStorage.setItem(toastKey, String(enYeni.id));
        } catch (e) {}

        if (drawerAcik && aktifSekme === 'mesajlar') return;
        direktToastTitle.textContent = enYeni.baslik || 'Yönetici Mesajı';
        direktToastBody.textContent = enYeni.icerik;
        direktToast.classList.remove('d-none');
    }

    async function sohbetAl(sessiz) {
        if (document.hidden && sessiz) return;
        try {
            const url = urls.sohbet + '?after_id=' + encodeURIComponent(String(sonSohbetId));
            const resp = await fetch(url, { headers: { 'Accept': 'application/json' } });
            if (!resp.ok) return;
            const data = await resp.json();

            if (onlineEl && typeof data.online_sayisi === 'number') {
                onlineEl.textContent = data.online_sayisi + ' çevrimiçi';
            }

            if (typeof data.okunmamis_direkt === 'number') {
                okunmamisDirekt = data.okunmamis_direkt;
            }
            if (data.en_yeni_direkt) {
                direktToastKontrol(data.en_yeni_direkt);
            }

            const enAltta = chatFeed ? (chatFeed.scrollHeight - chatFeed.scrollTop - chatFeed.clientHeight < 90) : true;
            mesajlariEkle(data.mesajlar || [], enAltta || !ilkYuklemeTamam);
            ilkYuklemeTamam = true;
            rozetleriGuncelle();
        } catch (e) {}
    }

    async function sohbetMesajSil(msgId, rowEl) {
        try {
            const resp = await fetch(urls.silBase.replace('/0/', '/' + msgId + '/'), {
                method: 'POST',
                headers: { 'X-CSRFToken': getCsrfToken() },
            });
            if (resp.ok && rowEl) {
                rowEl.remove();
                renderEdilenIdler.delete(msgId);
                if (!renderEdilenIdler.size) bosSohbetGoster();
            }
        } catch (e) {}
    }

    async function mesajlarimiYukle() {
        if (!inboxFeed) return;
        try {
            const resp = await fetch(urls.mesajlarim, { headers: { 'Accept': 'application/json' } });
            if (!resp.ok) return;
            const data = await resp.json();
            okunmamisDirekt = data.okunmamis_sayisi || 0;
            rozetleriGuncelle();

            inboxFeed.innerHTML = '';
            const liste = data.mesajlar || [];
            if (!liste.length) {
                const empty = document.createElement('div');
                empty.className = 'text-center text-muted small my-auto py-4';
                empty.innerHTML = '<i class="bi bi-inbox fs-3 d-block mb-2 opacity-50"></i>Yönetici tarafından gönderilmiş mesajınız yok.';
                inboxFeed.appendChild(empty);
                return;
            }

            liste.forEach(m => {
                const card = document.createElement('div');
                card.className = 'booklab-inbox-card' + (m.okundu_mu ? '' : ' unread');

                const top = document.createElement('div');
                top.className = 'd-flex justify-content-between align-items-start gap-2 mb-1';

                const baslik = document.createElement('div');
                baslik.className = 'fw-bold small text-dark';
                baslik.textContent = m.baslik;
                top.appendChild(baslik);

                const tarih = document.createElement('span');
                tarih.className = 'text-muted flex-shrink-0';
                tarih.style.fontSize = '0.72rem';
                tarih.textContent = m.tarih_str;
                top.appendChild(tarih);

                const govde = document.createElement('div');
                govde.className = 'small text-secondary mb-2';
                govde.style.whiteSpace = 'pre-wrap';
                govde.textContent = m.icerik;

                const alt = document.createElement('div');
                alt.className = 'd-flex justify-content-between align-items-center';

                const kim = document.createElement('span');
                kim.className = 'text-muted';
                kim.style.fontSize = '0.74rem';
                kim.textContent = 'Gönderen: ' + m.gonderen_ad;
                alt.appendChild(kim);

                if (!m.okundu_mu) {
                    const okBtn = document.createElement('button');
                    okBtn.type = 'button';
                    okBtn.className = 'btn btn-outline-primary btn-sm py-0 px-2';
                    okBtn.style.fontSize = '0.73rem';
                    okBtn.textContent = 'Okundu';
                    okBtn.addEventListener('click', () => tekMesajOkundu(m.id, card, okBtn));
                    alt.appendChild(okBtn);
                } else {
                    const okSpan = document.createElement('span');
                    okSpan.className = 'text-success';
                    okSpan.style.fontSize = '0.73rem';
                    okSpan.innerHTML = '<i class="bi bi-check2-all me-1"></i>Okundu';
                    alt.appendChild(okSpan);
                }

                card.appendChild(top);
                card.appendChild(govde);
                card.appendChild(alt);
                inboxFeed.appendChild(card);
            });
        } catch (e) {}
    }

    async function tekMesajOkundu(msgId, cardEl, btnEl) {
        try {
            const resp = await fetch(urls.okundu, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken(),
                },
                body: JSON.stringify({ mesaj_id: msgId }),
            });
            if (!resp.ok) return;
            const data = await resp.json();
            okunmamisDirekt = data.okunmamis_sayisi || 0;
            rozetleriGuncelle();
            if (cardEl) cardEl.classList.remove('unread');
            if (btnEl) {
                const okSpan = document.createElement('span');
                okSpan.className = 'text-success';
                okSpan.style.fontSize = '0.73rem';
                okSpan.innerHTML = '<i class="bi bi-check2-all me-1"></i>Okundu';
                btnEl.replaceWith(okSpan);
            }
        } catch (e) {}
    }

    if (markAllBtn) {
        markAllBtn.addEventListener('click', async function () {
            try {
                const resp = await fetch(urls.okundu, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken(),
                    },
                    body: JSON.stringify({ hepsi: true }),
                });
                if (resp.ok) {
                    okunmamisDirekt = 0;
                    rozetleriGuncelle();
                    mesajlarimiYukle();
                }
            } catch (e) {}
        });
    }

    if (chatForm) {
        chatForm.addEventListener('submit', async function (e) {
            e.preventDefault();
            const icerik = (chatInput.value || '').trim();
            if (!icerik) return;
            chatError.classList.add('d-none');

            try {
                const resp = await fetch(urls.gonder, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken(),
                    },
                    body: JSON.stringify({ icerik: icerik }),
                });
                const data = await resp.json();
                if (!resp.ok) {
                    chatError.textContent = data.error || 'Mesaj gönderilemedi.';
                    chatError.classList.remove('d-none');
                    return;
                }
                chatInput.value = '';
                if (data.mesaj) {
                    mesajlariEkle([data.mesaj], true);
                }
            } catch (err) {
                chatError.textContent = 'Bağlantı hatası. Lütfen tekrar deneyin.';
                chatError.classList.remove('d-none');
            }
        });
    }

    function pollPlanla() {
        if (pollTimer) clearInterval(pollTimer);
        const aralik = drawerAcik ? 4000 : 20000;
        pollTimer = setInterval(() => sohbetAl(true), aralik);
    }

    drawerEl.addEventListener('shown.bs.offcanvas', function () {
        drawerAcik = true;
        if (direktToast) direktToast.classList.add('d-none');
        if (aktifSekme === 'sohbet') {
            okunmamisSohbet = 0;
            rozetleriGuncelle();
            sohbetAl(false);
            if (chatInput) chatInput.focus();
        } else {
            mesajlarimiYukle();
        }
        pollPlanla();
    });

    drawerEl.addEventListener('hidden.bs.offcanvas', function () {
        drawerAcik = false;
        pollPlanla();
    });

    document.addEventListener('visibilitychange', function () {
        if (!document.hidden) sohbetAl(true);
    });

    window.booklabMesajlariAc = function () {
        if (direktToast) direktToast.classList.add('d-none');
        sekmeDegistir('mesajlar');
        const oc = bootstrap.Offcanvas.getOrCreateInstance(drawerEl);
        oc.show();
    };

    window.booklabDirektToastKapat = function () {
        if (direktToast) direktToast.classList.add('d-none');
    };

    /* Başlangıç yüklemesi + düşük maliyetli arka plan döngüsü */
    sohbetAl(false);
    pollPlanla();
})();
