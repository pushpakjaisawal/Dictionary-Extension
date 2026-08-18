import os
import zipfile
import json
import struct
import zlib
import shutil

def create_simple_png(filename, color=(59, 130, 246)):
    """
    Generate a simple 128x128 PNG icon programmatically.
    
    This function creates a blue gradient icon with a white "L" letter,
    avoiding the need for external image files. It uses the PNG specification
    directly via struct and zlib modules.
    
    Args:
        filename (str): Output path for the PNG file
        color (tuple): RGB tuple for the base color (default: blue)
    """
    size = 128
    pixels = []
    for y in range(size):
        for x in range(size):
            r = int(color[0] * 0.8 + (x / size) * 0.2 * color[0])
            g = int(color[1] * 0.8 + (y / size) * 0.2 * color[1])
            b = int(color[2] * 0.8 + ((x+y) / (2*size)) * 0.2 * color[2])
            pixels.extend([r, g, b, 255])
    
    # Draw white "L" shape in center
    for y in range(40, 100):
        for x in range(40, 60):
            idx = (y * size + x) * 4
            pixels[idx:idx+4] = [255, 255, 255, 255]
    for y in range(80, 100):
        for x in range(40, 90):
            idx = (y * size + x) * 4
            pixels[idx:idx+4] = [255, 255, 255, 255]
            
    def png_chunk(chunk_type, data):
        """Create a PNG chunk with proper length and CRC32 checksum."""
        chunk_len = struct.pack('>I', len(data))
        chunk_crc = struct.pack('>I', zlib.crc32(chunk_type + data) & 0xffffffff)
        return chunk_len + chunk_type + data + chunk_crc
        
    signature = b'\x89PNG\r\n\x1a\n'
    ihdr_data = struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)
    raw_data = b''.join(b'\x00' + bytes(pixels[y*size*4:(y+1)*size*4]) for y in range(size))
    
    with open(filename, 'wb') as f:
        f.write(signature + png_chunk(b'IHDR', ihdr_data) + 
                png_chunk(b'IDAT', zlib.compress(raw_data, 9)) + 
                png_chunk(b'IEND', b''))

def build_extension():
    """
    Main build function that generates all extension files.
    
    Creates a complete, production-ready Chrome extension with:
    - manifest.json (MV3 configuration)
    - background.js (Service worker)
    - content.js (Injected content script)
    - popup.html + popup.js (Dashboard UI)
    - README.md + ARCHITECTURE.md (Documentation)
    - Placeholder icons
    """
    dir_name = 'LexiQuick_Extension'
    if os.path.exists(dir_name):
        shutil.rmtree(dir_name)
    os.makedirs(dir_name)

    # ========================================================================
    # 1. MANIFEST.JSON - Extension Configuration
    # ========================================================================
    # The manifest is the contract between the extension and Chrome.
    # It declares permissions, scripts, and metadata.
    # 
    # Key permissions:
    # - storage: For persisting user preferences, history, and saved words
    # - windows: For creating and managing dictionary popup windows
    # - tabs: For updating tab URLs when reusing windows
    # - host_permissions <all_urls>: Required to inject content script on any webpage
    # ========================================================================
    manifest = {
        "manifest_version": 3,
        "name": "LexiQuick: Vocabulary Manager",
        "version": "6.1.0",
        "description": "Premium dictionary lookup with 6 sources including Vocabulary.com",
        "permissions": ["storage", "windows", "tabs"],
        "host_permissions": ["<all_urls>"],
        "background": {"service_worker": "background.js"},
        "content_scripts": [{
            "matches": ["<all_urls>"],
            "js": ["content.js"],
            "run_at": "document_idle",
            "all_frames": True
        }],
        "action": {
            "default_popup": "popup.html",
            "default_title": "LexiQuick Dashboard",
            "default_icon": {"16": "icon16.png", "48": "icon48.png", "128": "icon128.png"}
        },
        "icons": {"16": "icon16.png", "48": "icon48.png", "128": "icon128.png"}
    }
    with open(os.path.join(dir_name, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)

    # ========================================================================
    # 2. BACKGROUND.JS - Service Worker
    # ========================================================================
    # ARCHITECTURAL OVERVIEW:
    # This is the background service worker that manages:
    # 1. Dictionary popup window lifecycle (creation and reuse)
    # 2. State bridging between content script and popup UI
    # 3. Persistent storage of window ID across service worker restarts
    # 
    # KEY CONCEPTS:
    # - Manifest V3 service workers are ephemeral (can be terminated when idle)
    # - We use chrome.storage.local to persist the dictionaryWindowId
    # - Window reuse prevents clutter by updating existing windows
    # - CRITICAL: chrome.windows.update() cannot change URL; must use chrome.tabs.update()
    # ========================================================================
    background_js = r"""/**
 * BACKGROUND.JS - Service Worker for LexiQuick Extension
 * 
 * RESPONSIBILITIES:
 * 1. Manage dictionary popup window lifecycle
 * 2. Implement window reuse to prevent clutter
 * 3. Bridge state between content script and popup
 * 4. Persist window ID across service worker restarts
 */

// Global cache for the dictionary popup window ID
// Provides fast in-memory access without hitting storage on every lookup
let cachedWindowId = null;

/**
 * Initialize service worker by loading cached window ID from storage
 * Runs immediately when the service worker starts or restarts
 */
chrome.storage.local.get('dictionaryWindowId', (result) => {
  if (result.dictionaryWindowId) {
    // Verify the window still exists (user might have closed it manually)
    chrome.windows.get(result.dictionaryWindowId, (window) => {
      if (!chrome.runtime.lastError && window) {
        cachedWindowId = result.dictionaryWindowId;
      } else {
        // Window is gone, clean up storage
        chrome.storage.local.remove('dictionaryWindowId');
      }
    });
  }
});

/**
 * Listen for window removal events
 * If user manually closes the dictionary popup, clear our cache
 */
chrome.windows.onRemoved.addListener((windowId) => {
  if (windowId === cachedWindowId) {
    cachedWindowId = null;
    chrome.storage.local.remove('dictionaryWindowId');
  }
});

/**
 * Message handler for requests from content script
 * @returns {boolean} True to keep message channel open for async responses
 */
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'openDictionaryPopup') {
    handleDictionaryRequest(request.url, sendResponse);
    return true;
  }
  if (request.action === 'updateLastWord') {
    // State bridge: Save the highlighted word so popup can auto-populate search bar
    chrome.storage.local.set({ lastSelectedWord: request.word });
    sendResponse({ status: 'updated' });
    return false;
  }
});

/**
 * Handle a dictionary lookup request
 * Checks user's preferred mode (popup vs tab) and opens dictionary accordingly
 */
async function handleDictionaryRequest(url, sendResponse) {
  const storageResult = await chrome.storage.local.get('openMode');
  const mode = storageResult.openMode || 'popup';
  
  if (mode === 'tab') {
    // MODE: New Tab - Create a new browser tab
    await chrome.tabs.create({ url: url, active: true });
    sendResponse({ status: 'success', mode: 'tab' });
  } else {
    // MODE: Popup Window - With intelligent reuse logic
    try {
      if (cachedWindowId) {
        // Attempt to reuse the existing window
        const tabs = await chrome.tabs.query({ windowId: cachedWindowId, active: true });
        if (tabs && tabs.length > 0) {
          // CRITICAL: Update the TAB's URL, not the window's URL
          await chrome.tabs.update(tabs[0].id, { url: url });
          await chrome.windows.update(cachedWindowId, { focused: true });
          sendResponse({ status: 'success', reused: true });
          return;
        }
      }
      
      // No cached window or reuse failed - Create a new popup window
      const newWindow = await chrome.windows.create({ 
        url: url, 
        type: 'popup',
        width: 450,
        height: 650,
        focused: true
      });
      cachedWindowId = newWindow.id;
      await chrome.storage.local.set({ dictionaryWindowId: newWindow.id });
      sendResponse({ status: 'success', reused: false });
    } catch (error) {
      sendResponse({ status: 'error', message: error.message });
    }
  }
}
"""
    with open(os.path.join(dir_name, 'background.js'), 'w', encoding='utf-8') as f:
        f.write(background_js)

    # ========================================================================
    # 3. CONTENT.JS - Injected Content Script
    # ========================================================================
    # ARCHITECTURAL OVERVIEW:
    # This script is injected into all webpages and handles:
    # 1. Detecting text selection (mouseup) to bridge state to popup
    # 2. Detecting double-clicks to trigger floating mini-toolbar
    # 3. Rendering the mini-toolbar using Shadow DOM for CSS isolation
    # 4. Saving words to history when user interacts with floating bar
    # 
    # KEY CONCEPTS:
    # - Shadow DOM provides complete CSS isolation from host page
    # - 'mousedown' (not 'click') avoids race condition with dblclick
    # - Text sanitization removes punctuation for clean dictionary URLs
    # - FIFO queue (max 50 words) for search history
    # - try-catch wrappers handle extension context invalidation
    # ========================================================================
    content_js = r"""/**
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
"""
    with open(os.path.join(dir_name, 'content.js'), 'w', encoding='utf-8') as f:
        f.write(content_js)

    # ========================================================================
    # 4. POPUP.HTML - Dashboard and Settings UI
    # ========================================================================
    # Single Page Application (SPA) pattern with two views:
    # 1. Dashboard: Search, history, saved words
    # 2. Settings: Display mode, dictionary toggles
    # 
    # Uses inline SVG for icons (no external dependencies)
    # CSS animations for smooth transitions
    # ========================================================================
    popup_html = r"""<!DOCTYPE html>
<html>
<head>
  <meta charset='UTF-8'>
  <style>
    /* GLOBAL STYLES */
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { 
      width: 340px; 
      font-family: system-ui, -apple-system, sans-serif; 
      background: #f8fafc; 
      color: #0f172a; 
      animation: fadeIn 0.2s ease-out; 
    }
    @keyframes fadeIn { 
      from { opacity: 0; transform: translateY(-5px); } 
      to { opacity: 1; transform: translateY(0); } 
    }
    
    /* HEADER */
    .header { 
      background: #ffffff; 
      padding: 16px; 
      border-bottom: 1px solid #e2e8f0; 
      display: flex; 
      align-items: center; 
      justify-content: space-between; 
    }
    .header-left { display: flex; align-items: center; gap: 12px; }
    .logo { 
      width: 36px; 
      height: 36px; 
      background: linear-gradient(135deg, #3b82f6, #2563eb); 
      border-radius: 8px; 
      display: flex; 
      align-items: center; 
      justify-content: center; 
      color: white; 
      font-weight: bold; 
      font-size: 20px; 
    }
    .header h1 { font-size: 16px; font-weight: 700; }
    .header p { font-size: 11px; color: #64748b; }
    .settings-icon { 
      cursor: pointer; 
      padding: 8px; 
      border-radius: 6px; 
      color: #64748b; 
      transition: all 0.2s ease; 
      display: flex; 
      align-items: center; 
      justify-content: center; 
    }
    .settings-icon:hover { 
      background: #f1f5f9; 
      color: #0f172a; 
      transform: rotate(45deg); 
    }
    .settings-icon:active { transform: scale(0.9) rotate(45deg); }
    
    /* SEARCH SECTION */
    .search-section { 
      padding: 16px; 
      background: #ffffff; 
      border-bottom: 1px solid #e2e8f0; 
    }
    .search-row { display: flex; gap: 8px; margin-bottom: 8px; }
    #search-input { 
      flex: 1; 
      padding: 10px 12px; 
      border: 1px solid #cbd5e1; 
      border-radius: 6px; 
      font-size: 14px; 
      outline: none; 
      transition: all 0.2s; 
    }
    #search-input:focus { 
      border-color: #3b82f6; 
      box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1); 
    }
    #search-btn { 
      padding: 10px 16px; 
      background: #3b82f6; 
      color: white; 
      border: none; 
      border-radius: 6px; 
      font-weight: 600; 
      cursor: pointer; 
      transition: all 0.2s; 
    }
    #search-btn:hover { background: #2563eb; transform: translateY(-1px); }
    #search-btn:active { transform: translateY(1px); }
    .controls-row { display: flex; gap: 8px; }
    #dict-select { 
      flex: 1; 
      padding: 8px; 
      border: 1px solid #cbd5e1; 
      border-radius: 6px; 
      font-size: 13px; 
      background: #ffffff; 
      outline: none; 
    }
    #save-btn { 
      padding: 8px 16px; 
      background: #10b981; 
      color: white; 
      border: none; 
      border-radius: 6px; 
      font-weight: 600; 
      cursor: pointer; 
      font-size: 13px; 
      transition: all 0.2s; 
    }
    #save-btn:hover { background: #059669; transform: translateY(-1px); }
    #save-btn:active { transform: translateY(1px); }

    /* TABS */
    .tabs { 
      display: flex; 
      background: #ffffff; 
      border-bottom: 1px solid #e2e8f0; 
      position: relative; 
    }
    .tab { 
      flex: 1; 
      padding: 12px; 
      text-align: center; 
      font-size: 13px; 
      font-weight: 600; 
      color: #64748b; 
      cursor: pointer; 
      transition: all 0.2s; 
      position: relative; 
    }
    .tab:hover { color: #0f172a; background: #f8fafc; }
    .tab.active { color: #3b82f6; }
    .tab.active::after { 
      content: ''; 
      position: absolute; 
      bottom: 0; 
      left: 20%; 
      right: 20%; 
      height: 2px; 
      background: #3b82f6; 
      border-radius: 2px 2px 0 0; 
      transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1); 
    }

    /* CONTENT AREA */
    .content { height: 300px; overflow-y: auto; background: #ffffff; }
    .list-item { 
      display: flex; 
      justify-content: space-between; 
      align-items: center; 
      padding: 12px 16px; 
      border-bottom: 1px solid #f1f5f9; 
      transition: background 0.2s; 
    }
    .list-item:hover { background: #f8fafc; }
    .word-text { 
      font-size: 14px; 
      font-weight: 500; 
      cursor: pointer; 
      transition: color 0.2s; 
    }
    .word-text:hover { color: #3b82f6; }
    .item-actions { display: flex; gap: 8px; }
    .icon-btn { 
      background: none; 
      border: none; 
      cursor: pointer; 
      color: #94a3b8; 
      font-size: 16px; 
      padding: 4px; 
      border-radius: 4px; 
      transition: all 0.2s; 
    }
    .icon-btn:hover { transform: scale(1.1); }
    .icon-btn.save-icon:hover { color: #10b981; background: #dcfce7; }
    .icon-btn.delete-icon:hover { color: #ef4444; background: #fee2e2; }

    /* FOOTER */
    .footer { 
      padding: 12px 16px; 
      background: #ffffff; 
      border-top: 1px solid #e2e8f0; 
      display: flex; 
      justify-content: space-between; 
    }
    .footer-btn { 
      background: none; 
      border: none; 
      color: #64748b; 
      font-size: 12px; 
      cursor: pointer; 
      font-weight: 500; 
      transition: color 0.2s; 
    }
    .footer-btn:hover { color: #0f172a; }
    .empty-state { text-align: center; padding: 40px 20px; color: #94a3b8; font-size: 13px; }

    /* VIEW SWITCHING */
    .view-container { transition: opacity 0.2s ease; }
    .hidden { display: none; opacity: 0; }
    .visible { display: block; opacity: 1; animation: slideIn 0.2s ease-out; }
    @keyframes slideIn { 
      from { opacity: 0; transform: translateX(10px); } 
      to { opacity: 1; transform: translateX(0); } 
    }

    /* SETTINGS VIEW */
    .settings-header { 
      display: flex; 
      align-items: center; 
      gap: 12px; 
      padding: 16px; 
      background: #ffffff; 
      border-bottom: 1px solid #e2e8f0; 
    }
    .back-btn { 
      background: none; 
      border: none; 
      cursor: pointer; 
      font-size: 20px; 
      color: #64748b; 
      padding: 4px; 
      border-radius: 6px; 
      transition: all 0.2s; 
      display: flex; 
      align-items: center; 
      justify-content: center; 
    }
    .back-btn:hover { background: #f1f5f9; color: #0f172a; transform: translateX(-2px); }
    .settings-content { padding: 16px; background: #ffffff; min-height: 400px; }
    .settings-section { margin-bottom: 24px; }
    .settings-title { 
      font-size: 12px; 
      color: #64748b; 
      text-transform: uppercase; 
      letter-spacing: 0.5px; 
      margin-bottom: 12px; 
      font-weight: 600; 
    }
    .mode-option { 
      display: flex; 
      align-items: center; 
      gap: 12px; 
      padding: 12px; 
      background: #f8fafc; 
      border-radius: 8px; 
      margin-bottom: 8px; 
      cursor: pointer; 
      border: 2px solid transparent; 
      transition: all 0.2s; 
    }
    .mode-option:hover { background: #f1f5f9; transform: translateX(2px); }
    .mode-option.active { border-color: #3b82f6; background: #eff6ff; }
    .mode-option input[type='radio'] { width: 18px; height: 18px; cursor: pointer; accent-color: #3b82f6; }
    .mode-info { flex: 1; }
    .mode-title { 
      font-size: 14px; 
      color: #0f172a; 
      font-weight: 600; 
      margin-bottom: 2px; 
      display: flex; 
      align-items: center; 
      gap: 8px; 
    }
    .mode-desc { font-size: 12px; color: #64748b; }
    .dict-item { 
      display: flex; 
      align-items: center; 
      gap: 12px; 
      padding: 10px; 
      background: #f8fafc; 
      border-radius: 8px; 
      margin-bottom: 6px; 
      cursor: pointer; 
      transition: all 0.2s; 
    }
    .dict-item:hover { background: #f1f5f9; transform: translateX(2px); }
    .dict-item input[type='checkbox'] { width: 18px; height: 18px; cursor: pointer; accent-color: #3b82f6; }
    .dict-item img { width: 24px; height: 24px; border-radius: 4px; object-fit: contain; }
    .dict-item label { 
      flex: 1; 
      cursor: pointer; 
      font-size: 14px; 
      color: #0f172a; 
      font-weight: 500; 
      display: flex; 
      align-items: center; 
      gap: 8px; 
    }
    .settings-footer { 
      padding: 12px 16px; 
      background: #ffffff; 
      border-top: 1px solid #e2e8f0; 
      text-align: center; 
      font-size: 11px; 
      color: #94a3b8; 
    }
  </style>
</head>
<body>
  <!-- DASHBOARD VIEW -->
  <div id='dashboard-view' class='view-container visible'>
    <div class='header'>
      <div class='header-left'>
        <div class='logo'>L</div>
        <div><h1>LexiQuick</h1><p>Vocabulary Manager</p></div>
      </div>
      <div class='settings-icon' id='open-settings' title='Settings'>
        <svg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='3'></circle><path d='M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z'></path></svg>
      </div>
    </div>
    <div class='search-section'>
      <div class='search-row'>
        <input type='text' id='search-input' placeholder='Type or highlight a word...'>
        <button id='search-btn'>Search</button>
      </div>
      <div class='controls-row'>
        <select id='dict-select'></select>
        <button id='save-btn'>+ Save Word</button>
      </div>
    </div>
    <div class='tabs'>
      <div class='tab active' data-tab='history'>Recent History</div>
      <div class='tab' data-tab='saved'>Saved Words</div>
    </div>
    <div class='content' id='content-area'></div>
    <div class='footer'>
      <button class='footer-btn' id='clear-history'>Clear History</button>
      <button class='footer-btn' id='export-saved'>Export Saved (CSV)</button>
    </div>
  </div>

  <!-- SETTINGS VIEW -->
  <div id='settings-view' class='view-container hidden'>
    <div class='settings-header'>
      <button class='back-btn' id='back-to-dashboard'>
        <svg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><line x1='19' y1='12' x2='5' y2='12'></line><polyline points='12 19 5 12 12 5'></polyline></svg>
      </button>
      <h1>LexiQuick Settings</h1>
    </div>
    <div class='settings-content'>
      <div class='settings-section'>
        <div class='settings-title'>Open Dictionary In</div>
        <div class='mode-option' data-mode='popup'>
          <input type='radio' name='openMode' value='popup'>
          <div class='mode-info'><div class='mode-title'>Popup Window</div><div class='mode-desc'>Compact floating window (reuses same window)</div></div>
        </div>
        <div class='mode-option' data-mode='tab'>
          <input type='radio' name='openMode' value='tab'>
          <div class='mode-info'><div class='mode-title'>New Tab</div><div class='mode-desc'>Opens in new browser tab</div></div>
        </div>
      </div>
      <div class='settings-section'>
        <div class='settings-title'>Active Dictionaries</div>
        <div id='settings-dict-list'></div>
      </div>
    </div>
    <div class='settings-footer'>Double-click any word to use</div>
  </div>
  <script src='popup.js'></script>
</body>
</html>
"""
    with open(os.path.join(dir_name, 'popup.html'), 'w', encoding='utf-8') as f:
        f.write(popup_html)

    # ========================================================================
    # 5. POPUP.JS - Dashboard and Settings Logic
    # ========================================================================
    # ARCHITECTURAL OVERVIEW:
    # This script manages the extension popup UI, handling:
    # 1. Rendering the dashboard (search, history, saved words)
    # 2. Rendering the settings view (display mode, dictionary toggles)
    # 3. Handling navigation between dashboard and settings
    # 4. Listening for storage changes to update UI in real-time
    # 
    # KEY CONCEPTS:
    # - Single Page Application (SPA) pattern for view switching
    # - chrome.storage.onChanged for real-time synchronization
    # - FIFO queue management for search history
    # ========================================================================
    popup_js = r"""/**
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
"""
    with open(os.path.join(dir_name, 'popup.js'), 'w', encoding='utf-8') as f:
        f.write(popup_js)

    # ========================================================================
    # 6. README.MD - User Documentation
    # ========================================================================
    readme_md = r"""# LexiQuick: Vocabulary Manager

A sleek, lightweight Chrome extension that provides instant dictionary lookups from 6 sources including Vocabulary.com, search history, and a vocabulary builder. Double-click any word on any webpage to instantly access definitions.

## Features

- **6 Dictionary Sources**: Thesaurus, Collins, Cambridge, Oxford, Merriam-Webster, and Vocabulary.com
- **Instant Lookup**: Double-click any word to see a floating toolbar with dictionary icons
- **Two Display Modes**:
  - Popup Window: Compact floating window that reuses the same window (no clutter!)
  - New Tab: Opens dictionary in a new browser tab
- **Vocabulary Builder**: Save words to a persistent list and export them as CSV
- **Search History**: Automatically tracks the last 50 words you looked up
- **Customizable**: Enable/disable dictionaries in the settings
- **Privacy-First**: No data collection, no tracking, all data stored locally

## Installation

1. Run `python build_lexiquick.py` to generate the extension files
2. Unzip `LexiQuick_Extension.zip`
3. Open Chrome and navigate to `chrome://extensions`
4. Enable **Developer mode** (toggle in top-right corner)
5. Click **Load unpacked** and select the `LexiQuick_Extension` folder

## Usage

### Basic Lookup
1. **Double-click** any word on a webpage
2. A **mini-toolbar** appears with dictionary icons
3. **Click** a dictionary icon to view the definition
4. The dictionary opens based on your selected mode (popup or new tab)

### Dashboard
1. **Click the extension icon** in your browser toolbar
2. Use the **Search bar** to look up words manually
3. View your **Recent History** or **Saved Words** in the tabs below
4. Click the **gear icon** to access settings

### Settings
- **Open Dictionary In**: Choose between Popup Window or New Tab mode
- **Active Dictionaries**: Check/uncheck dictionaries to show/hide them in the floating bar

## Privacy & Security

- **No Data Collection**: All processing happens locally in your browser
- **No Accounts**: No sign-up or login required
- **No Tracking**: Zero analytics or telemetry
- **Local Storage**: History and saved words are stored in chrome.storage.local

## License

This project is licensed under the MIT License.
"""
    with open(os.path.join(dir_name, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_md)

    # ========================================================================
    # 7. ARCHITECTURE.MD - Technical Documentation
    # ========================================================================
    architecture_md = r"""# LexiQuick Architecture Documentation

This document provides a deep dive into the technical architecture of the LexiQuick Chrome extension.

## System Overview

LexiQuick is a Chrome extension built on **Manifest V3**. It follows a **three-tier architecture**:

1. **Content Script (content.js)**: Injected into webpages. Detects double-clicks, extracts text, renders the floating mini-toolbar using Shadow DOM for CSS isolation.
2. **Service Worker (background.js)**: Manages the dictionary popup window lifecycle. Implements the window reuse pattern to prevent clutter. Persists state in chrome.storage.local.
3. **Settings Popup (popup.html/js)**: The UI that appears when clicking the extension icon. Allows users to toggle display modes and enable/disable dictionaries.

## Key Design Decisions

### 1. Shadow DOM for UI Isolation
The floating mini-toolbar is rendered inside a Shadow DOM. This prevents the host page's CSS from affecting our UI, and our CSS from affecting the host page. This is critical for compatibility with sites that use aggressive CSS resets.

### 2. Window Reuse Pattern
Instead of creating a new window for every lookup, we track the window ID and reuse it. 
- **Critical Fix**: chrome.windows.update() does NOT accept a url property. To navigate a window, we must query its active tab and use chrome.tabs.update().
- **Persistence**: We store the windowId in chrome.storage.local so it survives service worker restarts.

### 3. State Bridging
Chrome popups close when you click away. To allow users to highlight text and then open the popup, we use a "State Bridge":
- The content script listens for mouseup events
- It saves the selected word to chrome.storage.local
- When the popup opens, it reads this "last selected word" and auto-populates the search bar

### 4. Real-time UI Synchronization
The popup listens for chrome.storage.onChanged events. If the user interacts with the extension on a webpage, the popup's history list updates instantly.

## Critical Bug Fixes

### Bug 1: Window Update API Misuse
**Symptom**: Unexpected property: 'url' error
**Root Cause**: chrome.windows.update() does NOT accept a url property
**Fix**: Query the active tab in the window (chrome.tabs.query), update the tab's URL (chrome.tabs.update), and then focus the window (chrome.windows.update)

### Bug 2: Service Worker State Loss
**Symptom**: Window reuse stops working after a few minutes
**Root Cause**: Service workers are terminated when idle
**Fix**: Store windowId in chrome.storage.local (durable) and reload it on service worker startup

### Bug 3: Race Condition with Outside-Click
**Symptom**: Popup opens and immediately closes
**Root Cause**: The click event fires after dblclick
**Fix**: Use mousedown instead of click for the outside-click listener

### Bug 4: Extension Context Invalidation
**Symptom**: Error when extension is reloaded while content script is running
**Fix**: Wrap chrome.runtime.sendMessage calls in try-catch blocks

## Performance Considerations

- **Content Script Injection**: Uses document_idle to ensure the page is fully loaded
- **Storage Operations**: Minimized to user interactions only
- **Shadow DOM**: Slightly higher overhead than regular DOM, but negligible for our small UI
- **Global Variables**: Use cachedWindowId for fast in-memory access, backed by storage for durability

## Security Model

- **Minimal Permissions**: Only requests storage, windows, and tabs
- **No Remote Code**: All code is bundled in the extension
- **Text Sanitization**: Strips punctuation from selected text to prevent URL injection
- **Shadow DOM Isolation**: Host page scripts cannot access our UI

## Extension Points

### Adding a New Dictionary
1. Add entry to DICTIONARIES array in content.js and popup.js
2. Reload extension

### Adding a New Display Mode
1. Add radio button in popup.html
2. Add handler in popup.js
3. Add case in background.js handleDictionaryRequest()
"""
    with open(os.path.join(dir_name, 'ARCHITECTURE.md'), 'w', encoding='utf-8') as f:
        f.write(architecture_md)

    # ========================================================================
    # 8. Generate Icons & Zip
    # ========================================================================
    create_simple_png(os.path.join(dir_name, 'icon16.png'))
    create_simple_png(os.path.join(dir_name, 'icon48.png'))
    create_simple_png(os.path.join(dir_name, 'icon128.png'))

    zip_name = 'LexiQuick_Extension.zip'
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(dir_name):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, os.path.dirname(dir_name))
                zipf.write(file_path, arcname)

    print("=" * 70)
    print("LexiQuick v6.1.0 Packaged Successfully!")
    print("=" * 70)
    print(f"\nOutput: {zip_name}")
    print("\nPackage Contents:")
    print("  - manifest.json       (Extension configuration)")
    print("  - background.js       (Service worker - documented)")
    print("  - content.js          (Content script - documented)")
    print("  - popup.html          (Dashboard UI - documented)")
    print("  - popup.js            (UI logic - documented)")
    print("  - icon16/48/128.png   (Extension icons)")
    print("  - README.md           (User documentation)")
    print("  - ARCHITECTURE.md     (Technical documentation)")
    print("\n6 Dictionaries: Thesaurus, Collins, Cambridge, Oxford,")
    print("                Merriam-Webster, Vocabulary.com")
    print("\nNext Steps:")
    print("  1. Unzip the file")
    print("  2. Go to chrome://extensions")
    print("  3. Enable Developer mode")
    print("  4. Click 'Load unpacked'")
    print("  5. Select the LexiQuick_Extension folder")
    print("=" * 70)

if __name__ == "__main__":
    build_extension()