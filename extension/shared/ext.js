// 확장앱 전용 동작(웹앱 코드는 건드리지 않음)
(() => {
  const mode = document.documentElement.dataset.mode || 'tab';
  const api = (typeof chrome !== 'undefined' && chrome.runtime && chrome.runtime.getURL) ? chrome : null;

  // 팝업: 오른쪽 아래 '새 탭에서 크게 보기' 버튼
  if (mode === 'popup' && api) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ext-open';
    b.textContent = '새 탭에서 크게 보기';
    b.addEventListener('click', () => {
      api.tabs.create({ url: api.runtime.getURL('index.html') + location.hash });
      window.close();
    });
    document.body.appendChild(b);
  }

  // 대화상자 '닫기' 버튼(웹앱의 onclick="….close()"를 data-ext-close로 바꾼 것)
  document.addEventListener('click', (e) => {
    const btn = e.target.closest && e.target.closest('[data-ext-close]');
    if (!btn) return;
    const dlg = btn.closest('dialog');
    if (dlg) dlg.close();
  });
})();
