/**
 * CONTENT.JS - Injected into Every Webpage
 * 
 * RESPONSIBILITIES:
 * 1. Detect text selection to bridge state to popup
 * 2. Detect double-clicks to trigger floating mini-toolbar
 * 3. Render mini-toolbar using Shadow DOM for CSS isolation
 * 4. Save words to history when user interacts with floating bar
 */

// Complete list of supported dictionaries with metadata
const ALL_DICTIONARIES = [
  { id: 'thesaurus', name: 'Thesaurus', baseUrl: 'https://www.thesaurus.com/browse/', icon: 'https://www.google.com/s2/favicons?domain=thesaurus.com&sz=64' },
  { id: 'collins', name: 'Collins', baseUrl: 'https://www.collinsdictionary.com/dictionary/english/', icon: 'https://www.google.com/s2/favicons?domain=collinsdictionary.com&sz=64' },
  { id: 'cambridge', name: 'Cambridge', baseUrl: 'https://dictionary.cambridge.org/dictionary/english/', icon: 'https://www.google.com/s2/favicons?domain=cambridge.org&sz=64' },
  { id: 'oxford', name: 'Oxford', baseUrl: 'https://www.oxfordlearnersdictionaries.com/definition/english/', icon: 'https://www.google.com/s2/favicons?domain=oxfordlearnersdictionaries.com&sz=64' },
  { id: 'merriam', name: 'Merriam-Webster', baseUrl: 'https://www.merriam-webster.com/dictionary/', icon: 'https://www.google.com/s2/favicons?domain=merriam-webster.com&sz=64' },
  { id: 'vocabulary', name: 'Vocabulary.com', baseUrl: 'https://www.vocabulary.com/dictionary/', icon: 'https://www.google.com/s2/favicons?domain=vocabulary.com&sz=64' }
];

/**
 * Save a word to the search history
 * Implements a FIFO (First-In-First-Out) queue with max size of 50
 */
async function saveToHistory(word) {
  try {
    const storage = await chrome.storage.local.get('searchHistory');
    let history = storage.searchHistory || [];
    history = history.filter(w => w !== word);
    history.unshift(word);
    if (history.length > 50) history.pop();
    await chrome.storage.local.set({ searchHistory: history });
  } catch (error) {}
}

/**
 * Listen for mousedown events to detect clicks outside the floating bar
 * Uses composedPath() to correctly detect clicks outside Shadow DOM
 */
document.addEventListener('mousedown', (e) => {
  const host = document.getElementById('lexiquick-host');
  if (host && !e.composedPath().includes(host)) host.remove();
});

/**
 * Listen for double-click events to trigger the floating mini-toolbar
 * Wrapped in try-catch to handle extension context invalidation
 */
document.addEventListener('dblclick', (event) => {
  try {
    let rawWord = window.getSelection().toString().trim();
    if (!rawWord) return;
    const cleanWord = rawWord.replace(/[^a-zA-Z'-]/g, '').toLowerCase();
    if (!cleanWord || cleanWord.length < 2) return; 
    chrome.runtime.sendMessage({ action: 'updateLastWord', word: cleanWord });
    showMiniBar(event.clientX, event.clientY, cleanWord);
  } catch (error) {
    console.log('[LexiQuick] Extension context invalidated');
  }
});

/**
 * Render the floating mini-toolbar with dictionary icons
 * Uses Shadow DOM for complete CSS isolation from host page
 */
async function showMiniBar(x, y, word) {
  let activeDicts = ALL_DICTIONARIES;
  try {
    const storage = await chrome.storage.local.get('enabledDicts');
    const enabledDicts = storage.enabledDicts || ALL_DICTIONARIES.map(d => d.id);
    activeDicts = ALL_DICTIONARIES.filter(d => enabledDicts.includes(d.id));
  } catch (error) {}
  
  if (activeDicts.length === 0) return;

  const existingHost = document.getElementById('lexiquick-host');
  if (existingHost) existingHost.remove();

  const host = document.createElement('div');
  host.id = 'lexiquick-host';
  host.style.cssText = `position: fixed; left: ${x + 10}px; top: ${y + 15}px; z-index: 2147483647; pointer-events: auto;`;
  document.body.appendChild(host);

  const shadow = host.attachShadow({ mode: 'open' });
  shadow.innerHTML = `
    <style>
      @keyframes popIn { 
        0% { transform: scale(0.9) translateY(5px); opacity: 0; } 
        100% { transform: scale(1) translateY(0); opacity: 1; } 
      }
      .mini-bar { 
        background: rgba(255, 255, 255, 0.85); 
        backdrop-filter: blur(12px); 
        -webkit-backdrop-filter: blur(12px); 
        border-radius: 12px; 
        box-shadow: 0 10px 40px rgba(0,0,0,0.08), 0 2px 10px rgba(0,0,0,0.04); 
        padding: 6px; 
        display: flex; 
        gap: 6px; 
        border: 1px solid rgba(255, 255, 255, 0.6); 
        animation: popIn 0.3s cubic-bezier(0.34, 1.56, 0.64, 1) forwards; 
      }
      .dict-icon { 
        width: 32px; 
        height: 32px; 
        border-radius: 8px; 
        cursor: pointer; 
        background: #fff; 
        display: flex; 
        justify-content: center; 
        align-items: center; 
        transition: transform 0.2s cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 0.2s; 
        box-shadow: 0 2px 5px rgba(0,0,0,0.05); 
      }
      .dict-icon:hover { 
        transform: scale(1.15) translateY(-2px); 
        box-shadow: 0 5px 15px rgba(0,0,0,0.1); 
      }
      .dict-icon:active { 
        transform: scale(0.95); 
      }
      .dict-icon img { 
        width: 20px; 
        height: 20px; 
        object-fit: contain; 
      }
    </style>
    <div class='mini-bar' id='bar-container'></div>
  `;

  const bar = shadow.getElementById('bar-container');
  activeDicts.forEach(dict => {
    const btn = document.createElement('div');
    btn.className = 'dict-icon';
    btn.innerHTML = `<img src='${dict.icon}' alt='${dict.name}'>`;
    btn.onclick = () => {
      saveToHistory(word);
      try {
        chrome.runtime.sendMessage({ 
          action: 'openDictionaryPopup', 
          url: `${dict.baseUrl}${encodeURIComponent(word)}` 
        });
      } catch (error) {
        console.log('[LexiQuick] Extension context invalidated');
      }
      host.remove();
    };
    bar.appendChild(btn);
  });
}
