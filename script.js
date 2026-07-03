document.addEventListener('DOMContentLoaded', () => {
    // 1. 资讯加载：远程优先，失败时降级到本地 news.json
    const rssUrl = "https://www.gcores.com/rss";
    const api = `https://api.rss2json.com/v1/api.json?rss_url=${encodeURIComponent(rssUrl)}`;

    fetch(api)
        .then(res => res.json())
        .then(data => renderNews(data.items.slice(0, 3)))
        .catch(() => {
            // 网络或 API 失败，使用本地 news.json
            fetch('news.json')
                .then(res => res.json())
                .then(items => renderNews(items))
                .catch(() => {
                    document.getElementById('news-box').innerHTML =
                        '<div class="news-card-real"><div class="news-title">资讯服务暂不可用</div></div>';
                });
        });

    function renderNews(items) {
        const box = document.getElementById('news-box');
        box.innerHTML = '';
        items.forEach(item => {
            const div = document.createElement('div');
            div.className = 'news-card-real';
            div.innerHTML = `<a href="${item.link || '#'}" target="_blank" style="text-decoration:none; color:inherit;"><div class="news-title">${item.title}</div></a>`;
            box.appendChild(div);
        });
    }

    // 2. 预加载原神数据
    window.genshinData = null;
    window.genshinReady = false;

    loadGenshinData().then(data => {
        if (data) {
            window.genshinData = data;
            window.genshinReady = true;
            updateGenshinDisplay(data);
        }
    });
});

// 加载 data.json，返回 Promise
function loadGenshinData() {
    return fetch('data.json?t=' + new Date().getTime())
        .then(res => res.json())
        .catch(err => {
            console.error("❌ 数据加载失败", err);
            return null;
        });
}

// 完整更新界面
function updateGenshinDisplay(data) {
    if (!data) return;

    try {
        // 基础统计
        const stats = data.stats || {};
        setText('gs-days', stats.active_day_number);
        setText('gs-abyss', stats.spiral_abyss);
        setText('gs-achieve', stats.achievement_number);
        setText('gs-chars', stats.avatar_number);

        // 实时便笺
        const note = data.daily_note || {};
        setText('gs-resin', `${note.current_resin || 0} / ${note.max_resin || 200}`);
        setText('gs-coin', note.current_home_coin || 0);
        setText('gs-task', note.remain_task_num || 0);
        setText('gs-expedition', `${note.current_expedition_num || 0} / ${note.max_expedition_num || 5}`);

        // 玩家信息
        const player = data.player || {};
        const nameEl = document.querySelector('.hoyo-player-name');
        if (nameEl) {
            nameEl.innerHTML = `${player.name || '旅行者'} <span class="hoyo-player-lvl">Lv.${player.level || 1}</span>`;
        }
        const uidEl = document.querySelector('.hoyo-uid');
        if (uidEl) {
            uidEl.textContent = `${player.server || '天空岛'} | UID ${player.uid || '--'}`;
        }
        const avatarImg = document.querySelector('.hoyo-avatar-box img');
        if (avatarImg && player.avatar) {
            avatarImg.src = player.avatar;
        }

        // 动态渲染角色列表
        const chars = data.avatars || [];
        const showcase = document.querySelector('.hoyo-char-showcase');
        if (showcase) {
            if (chars.length > 0) {
                showcase.innerHTML = chars.slice(0, 8).map(char => `
                    <div class="hoyo-char-header">
                        <span>${char.name || '??'} ${getRarityStars(char.rarity)}</span>
                        <span style="color:#b08a35;">Lv.${char.level || 1}</span>
                    </div>
                `).join('');
            } else {
                showcase.innerHTML = '<div style="color:#7f7c6d; padding: 8px;">暂无角色数据</div>';
            }
        }
    } catch (err) {
        console.error("❌ 更新显示数据失败:", err);
    }
}

function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val ?? '--';
}

function getRarityStars(rarity) {
    return '⭐'.repeat(rarity || 4);
}

// 打开模态框（确保数据就绪）
function openModal(type) {
    const modal = document.getElementById('global-modal');
    if (!modal) return;

    if (type === 'gs') {
        document.getElementById('view-gs').style.display = 'block';
        document.getElementById('view-ak').style.display = 'none';

        if (window.genshinReady) {
            updateGenshinDisplay(window.genshinData);
        } else {
            // 数据尚未加载完成，先显示 loading 文字，再异步获取
            const showcase = document.querySelector('.hoyo-char-showcase');
            if (showcase) showcase.innerHTML = '<div style="color:#7f7c6d; padding: 8px;">正在加载角色数据...</div>';
            loadGenshinData().then(data => {
                if (data) {
                    window.genshinData = data;
                    window.genshinReady = true;
                    updateGenshinDisplay(data);
                }
            });
        }
    } else if (type === 'ak') {
        document.getElementById('view-ak').style.display = 'block';
        document.getElementById('view-gs').style.display = 'none';
    }

    modal.classList.add('modal-visible');
}

function closeModal() {
    const modal = document.getElementById('global-modal');
    if (modal) modal.classList.remove('modal-visible');
}