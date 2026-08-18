/**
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
