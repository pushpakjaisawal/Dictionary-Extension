/**
 * POPUP.JS - Dashboard and Settings UI Logic
 * 
 * RESPONSIBILITIES:
 * 1. Render dashboard (search, history, saved words)
 * 2. Render settings view (display mode, dictionary toggles)
 * 3. Handle navigation between views
 * 4. Listen for storage changes to update UI in real-time
 */

// Dictionary metadata for UI rendering
const DICTIONARIES = [
  { id: 'thesaurus', name: 'Thesaurus', baseUrl: 'https://www.thesaurus.com/browse/', icon: 'https://www.google.com/s2/favicons?domain=thesaurus.com&sz=64' },
  { id: 'collins', name: 'Collins', baseUrl: 'https://www.collinsdictionary.com/dictionary/english/', icon: 'https://www.google.com/s2/favicons?domain=collinsdictionary.com&sz=64' },
  { id: 'cambridge', name: 'Cambridge', baseUrl: 'https://dictionary.cambridge.org/dictionary/english/', icon: 'https://www.google.com/s2/favicons?domain=cambridge.org&sz=64' },
  { id: 'oxford', name: 'Oxford', baseUrl: 'https://www.oxfordlearnersdictionaries.com/definition/english/', icon: 'https://www.google.com/s2/favicons?domain=oxfordlearnersdictionaries.com&sz=64' },
  { id: 'merriam', name: 'Merriam-Webster', baseUrl: 'https://www.merriam-webster.com/dictionary/', icon: 'https://www.google.com/s2/favicons?domain=merriam-webster.com&sz=64' },
  { id: 'vocabulary', name: 'Vocabulary.com', baseUrl: 'https://www.vocabulary.com/dictionary/', icon: 'https://www.google.com/s2/favicons?domain=vocabulary.com&sz=64' }
];

let currentTab = 'history';

/**
 * Initialize the popup UI
 * Loads data from storage, sets up event listeners, renders initial state
 */
async function init() {
  const dictSelect = document.getElementById('dict-select');
  DICTIONARIES.forEach(dict => {
    const opt = document.createElement('option');
    opt.value = dict.id;
    opt.textContent = dict.name;
    dictSelect.appendChild(opt);
  });
  
  const storage = await chrome.storage.local.get([
    'lastSelectedWord', 'searchHistory', 'savedWords', 'openMode', 'enabledDicts'
  ]);
  
  if (storage.lastSelectedWord) {
    document.getElementById('search-input').value = storage.lastSelectedWord;
  }
  
  document.getElementById('search-btn').addEventListener('click', performSearch);
  document.getElementById('save-btn').addEventListener('click', saveCurrentWord);
  document.getElementById('clear-history').addEventListener('click', clearHistory);
  document.getElementById('export-saved').addEventListener('click', exportSaved);
  document.getElementById('search-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') performSearch();
  });
  
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', (e) => {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      e.target.classList.add('active');
      currentTab = e.target.dataset.tab;
      renderContent(storage.searchHistory || [], storage.savedWords || []);
    });
  });
  
  document.getElementById('open-settings').addEventListener('click', showSettings);
  document.getElementById('back-to-dashboard').addEventListener('click', showDashboard);
  
  await initSettings(storage.openMode || 'popup', storage.enabledDicts || DICTIONARIES.map(d => d.id));
  renderContent(storage.searchHistory || [], storage.savedWords || []);
  
  // Listen for storage changes to update UI in real-time
  chrome.storage.onChanged.addListener((changes, namespace) => {
    if (namespace === 'local' && (changes.searchHistory || changes.savedWords)) {
      chrome.storage.local.get(['searchHistory', 'savedWords'], (data) => {
        renderContent(data.searchHistory || [], data.savedWords || []);
      });
    }
  });
}

/**
 * Initialize the settings view
 */
async function initSettings(openMode, enabledDicts) {
  document.querySelector(`input[value="${openMode}"]`).checked = true;
  document.querySelector(`.mode-option[data-mode="${openMode}"]`).classList.add('active');
  
  document.querySelectorAll('.mode-option').forEach(option => {
    option.addEventListener('click', async (e) => {
      if (e.target.type === 'radio') return;
      option.querySelector('input[type="radio"]').checked = true;
      await saveMode(option.dataset.mode);
    });
  });
  
  document.querySelectorAll('input[name="openMode"]').forEach(radio => {
    radio.addEventListener('change', async (e) => await saveMode(e.target.value));
  });
  
  const dictList = document.getElementById('settings-dict-list');
  dictList.innerHTML = '';
  DICTIONARIES.forEach(dict => {
    const item = document.createElement('div');
    item.className = 'dict-item';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.id = dict.id;
    checkbox.checked = enabledDicts.includes(dict.id);
    checkbox.addEventListener('change', saveDictionaries);
    const img = document.createElement('img');
    img.src = dict.icon;
    img.alt = dict.name;
    const label = document.createElement('label');
    label.htmlFor = dict.id;
    label.textContent = dict.name;
    item.appendChild(checkbox);
    item.appendChild(img);
    item.appendChild(label);
    dictList.appendChild(item);
  });
}

/** Switch to settings view */
function showSettings() { 
  document.getElementById('dashboard-view').classList.remove('visible');
  document.getElementById('dashboard-view').classList.add('hidden');
  document.getElementById('settings-view').classList.remove('hidden');
  document.getElementById('settings-view').classList.add('visible');
}

/** Switch to dashboard view */
function showDashboard() { 
  document.getElementById('settings-view').classList.remove('visible');
  document.getElementById('settings-view').classList.add('hidden');
  document.getElementById('dashboard-view').classList.remove('hidden');
  document.getElementById('dashboard-view').classList.add('visible');
}

/**
 * Perform a dictionary search
 */
async function performSearch() {
  const word = document.getElementById('search-input').value.trim().toLowerCase();
  if (!word) return;
  
  const dictId = document.getElementById('dict-select').value;
  const dict = DICTIONARIES.find(d => d.id === dictId);
  const url = `${dict.baseUrl}${encodeURIComponent(word)}`;
  
  chrome.runtime.sendMessage({ action: 'openDictionaryPopup', url: url });
  
  const storage = await chrome.storage.local.get('searchHistory');
  let history = storage.searchHistory || [];
  history = history.filter(w => w !== word);
  history.unshift(word);
  if (history.length > 50) history.pop();
  
  await chrome.storage.local.set({ searchHistory: history });
  renderContent(history, (await chrome.storage.local.get('savedWords')).savedWords || []);
}

/** Save the current word to saved words list */
async function saveCurrentWord() {
  const word = document.getElementById('search-input').value.trim().toLowerCase();
  if (!word) return;
  
  const storage = await chrome.storage.local.get('savedWords');
  let saved = storage.savedWords || [];
  if (!saved.includes(word)) {
    saved.unshift(word);
    await chrome.storage.local.set({ savedWords: saved });
    renderContent((await chrome.storage.local.get('searchHistory')).searchHistory || [], saved);
  }
}

/**
 * Render the content area (History or Saved Words)
 */
function renderContent(history, saved) {
  const container = document.getElementById('content-area');
  container.innerHTML = '';
  
  const list = currentTab === 'history' ? history : saved;
  
  if (list.length === 0) {
    container.innerHTML = `<div class="empty-state">No ${currentTab} yet. Search or save a word!</div>`;
    return;
  }

  list.forEach(word => {
    const item = document.createElement('div');
    item.className = 'list-item';
    
    const text = document.createElement('span');
    text.className = 'word-text';
    text.textContent = word;
    text.onclick = () => {
      document.getElementById('search-input').value = word;
      performSearch();
    };

    const actions = document.createElement('div');
    actions.className = 'item-actions';

    if (currentTab === 'history') {
      const saveBtn = document.createElement('button');
      saveBtn.className = 'icon-btn save-icon';
      saveBtn.innerHTML = '★';
      saveBtn.title = 'Save';
      saveBtn.onclick = async () => {
        const storage = await chrome.storage.local.get('savedWords');
        let savedList = storage.savedWords || [];
        if (!savedList.includes(word)) {
          savedList.unshift(word);
          await chrome.storage.local.set({ savedWords: savedList });
          renderContent(history, savedList);
        }
      };
      actions.appendChild(saveBtn);
    } else {
      const deleteBtn = document.createElement('button');
      deleteBtn.className = 'icon-btn delete-icon';
      deleteBtn.innerHTML = '×';
      deleteBtn.title = 'Remove';
      deleteBtn.onclick = async () => {
        const storage = await chrome.storage.local.get('savedWords');
        let savedList = storage.savedWords.filter(w => w !== word);
        await chrome.storage.local.set({ savedWords: savedList });
        renderContent(history, savedList);
      };
      actions.appendChild(deleteBtn);
    }

    item.appendChild(text);
    item.appendChild(actions);
    container.appendChild(item);
  });
}

/** Clear the entire search history */
async function clearHistory() {
  await chrome.storage.local.remove('searchHistory');
  renderContent([], (await chrome.storage.local.get('savedWords')).savedWords || []);
}

/** Export the saved words list as a CSV file */
async function exportSaved() {
  const storage = await chrome.storage.local.get('savedWords');
  const saved = storage.savedWords || [];
  if (saved.length === 0) return alert('No saved words to export!');

  let csvContent = "Word,Date Added\n";
  saved.forEach(word => {
    csvContent += `"${word}","${new Date().toLocaleString()}"\n`;
  });

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `LexiQuick_Saved_Words_${Date.now()}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

/** Save the display mode setting */
async function saveMode(mode) {
  document.querySelectorAll('.mode-option').forEach(opt => {
    opt.classList.toggle('active', opt.dataset.mode === mode);
  });
  await chrome.storage.local.set({ openMode: mode });
}

/** Save the enabled dictionaries setting */
async function saveDictionaries() {
  const enabledDicts = DICTIONARIES.map(dict => {
    const checkbox = document.getElementById(dict.id);
    return checkbox && checkbox.checked ? dict.id : null;
  }).filter(id => id !== null);
  await chrome.storage.local.set({ enabledDicts });
}

// Initialize the popup when it loads
init();
