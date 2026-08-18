# LexiQuick Architecture Documentation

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
