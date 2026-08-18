# 📚 LexiQuick — Vocabulary Manager

> ⚡ A sleek, lightweight Chrome extension for **instant word lookups, vocabulary building, and search history** — all while keeping your data completely private.

**LexiQuick** lets you double-click any word on a webpage and instantly access definitions from **6 popular dictionary sources** through a clean, floating toolbar.

---

## 🎬 Demo

<!-- Replace this with your GIF -->

![LexiQuick Demo](demo.gif)

> 💡 **Tip:** Add a `demo.gif` file to your repository and keep it in the root directory, or update the path above if you store it inside a `screenshots/` or `demo/` folder.

---

## ✨ Features

### 📖 6 Dictionary Sources

Get quick access to multiple trusted dictionary and thesaurus sources:

* 📘 **Thesaurus**
* 📕 **Collins**
* 📗 **Cambridge**
* 📙 **Oxford**
* 📔 **Merriam-Webster**
* 📚 **Vocabulary.com**

### ⚡ Instant Word Lookup

Simply **double-click any word** on a webpage to display a floating dictionary toolbar.

Choose your preferred dictionary with a single click.

### 🪟 Flexible Display Modes

Choose how dictionary results should open:

* 🪟 **Popup Window** — Opens definitions in a compact reusable window without creating unnecessary tabs.
* 🆕 **New Tab** — Opens the selected dictionary in a new browser tab.

### 🧠 Vocabulary Builder

Build your personal vocabulary collection:

* ⭐ Save words for later
* 📚 Maintain a persistent vocabulary list
* 📤 Export saved words as **CSV**

### 🕘 Search History

Automatically keeps track of your **last 50 lookups**, making it easy to revisit previously searched words.

### ⚙️ Customizable

Personalize your experience through the settings panel:

* ✅ Enable or disable individual dictionaries
* 🪟 Choose your preferred display mode
* 🎛️ Customize the floating dictionary toolbar

### 🔐 Privacy First

Your data stays on your device.

* 🚫 No data collection
* 🚫 No tracking
* 🚫 No analytics or telemetry
* 🚫 No account required
* 💾 Data stored locally using `chrome.storage.local`

---

## 🚀 Installation
First Download the "build_lexiquick.py" file

### 1️⃣ Generate the Extension

Run the build script:

```bash
python build_lexiquick.py
```

This generates the extension files and creates:

```text
LexiQuick_Extension.zip
```

### 2️⃣ Extract the Extension

Unzip:

```text
LexiQuick_Extension.zip
```

You should have a folder named:

```text
LexiQuick_Extension/
```

### 3️⃣ Open Chrome Extensions

Navigate to:

```text
chrome://extensions
```

### 4️⃣ Enable Developer Mode

Turn on **Developer mode** using the toggle in the top-right corner.

### 5️⃣ Load the Extension

Click:

**Load unpacked → Select `LexiQuick_Extension/`**

🎉 **LexiQuick is now installed!**

---

## 🧑‍💻 Usage

### 🔎 Basic Lookup

1. 🖱️ **Double-click** any word on a webpage.
2. 🎛️ A **mini-toolbar** appears with dictionary icons.
3. 📖 Click your preferred dictionary.
4. 🌐 The dictionary opens according to your selected display mode.

---

### 📊 Dashboard

Click the **LexiQuick extension icon** in your Chrome toolbar.

From the dashboard you can:

* 🔎 Search for words manually
* 🕘 View recent search history
* ⭐ View saved vocabulary
* ⚙️ Open extension settings

---

### ⚙️ Settings

Customize LexiQuick according to your preferences.

#### 🪟 Open Dictionary In

Choose between:

* **Popup Window**
* **New Tab**

#### 📚 Active Dictionaries

Enable or disable the dictionaries that appear in the floating lookup toolbar.

---

## 🏗️ How It Works

LexiQuick combines a lightweight Chrome extension interface with browser-based dictionary lookups.

```text
                🌐 Webpage
                    │
                    ▼
            🖱️ Double-click word
                    │
                    ▼
             🎛️ Floating Toolbar
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
    📘 Collins   📗 Oxford   📕 Cambridge
        │           │           │
        └───────────┼───────────┘
                    ▼
             📖 Dictionary
                    │
                    ▼
             💾 Local History
                    │
                    ▼
             ⭐ Saved Words
```

---

## 🔐 Privacy & Security

LexiQuick is designed with a **privacy-first architecture**.

| 🔒 Feature      | Status                   |
| --------------- | ------------------------ |
| Data collection | ❌ None                   |
| User accounts   | ❌ Not required           |
| Analytics       | ❌ None                   |
| Tracking        | ❌ None                   |
| Local storage   | ✅ `chrome.storage.local` |
| Vocabulary data | 💻 Stored locally        |

**Your search history and saved vocabulary remain stored locally in your browser.**

---

## 📦 Project Structure

```text
LexiQuick/
│
├── 📄 build_lexiquick.py
├── 📁 LexiQuick_Extension/
│   ├── 📄 manifest.json
│   ├── 📄 background.js
│   ├── 📄 content.js
│   ├── 📄 popup.html
│   ├── 📄 popup.js
│   ├── 🎨 styles.css
│   └── 🖼️ icons/
│
├── 📄 README.md
└── 📜 LICENSE
```

> The exact structure may vary depending on your current project files.

---

## 🛠️ Tech Stack

* 🌐 **Chrome Extension APIs**
* 🟨 **JavaScript**
* 🎨 **HTML / CSS**
* 🐍 **Python**
* 💾 **Chrome Storage API**
* 📚 **Dictionary Web Sources**

---

## 🎯 Project Goals

LexiQuick was built to make vocabulary research:

**⚡ Faster** → Instant lookup with double-click
**🧠 Smarter** → Multiple dictionary sources in one place
**📚 More Useful** → Save and revisit words
**🔐 More Private** → No accounts, tracking, or analytics
**🎨 Less Cluttered** → Reusable popup instead of unnecessary tabs

---

## 🚧 Future Improvements

Potential improvements for future versions:

* 🔊 Pronunciation and text-to-speech
* 🤖 AI-powered word explanations
* 📝 Example sentences
* 🧩 Synonym and antonym suggestions
* 📈 Vocabulary learning statistics
* 🃏 Flashcard-based learning
* 🌙 Dark mode
* 📱 Improved responsive dashboard

---

## 🤝 Contributing

Contributions, suggestions, and improvements are welcome!

1. 🍴 Fork the repository
2. 🌿 Create a feature branch
3. 💻 Make your changes
4. 📝 Commit your changes
5. 🚀 Open a Pull Request

---

## 📄 License

This project is licensed under the **MIT License**.

See the [`LICENSE`](LICENSE) file for details.

---

## 👨‍💻 Author

**Pushpak Jaisawal**



---

<div align="center">

### ⭐ If LexiQuick helped you, consider giving the repository a star!

**📚 Learn faster. 🔎 Search smarter. ⚡ Stay curious.**

</div>
