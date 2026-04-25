<h1 align="center">⚡ Time Synchronizer — ATD/CDT Sync Tool ⚡</h1>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:00e5ff,100:ff00e5&height=120&section=header&text=Time%20Sync&fontSize=32&fontColor=ffffff&animation=fadeIn"/>
</p>

<p align="center">
  <a href="./LICENSE">
    <img src="https://img.shields.io/badge/License-CBLSL%20v2.0-red?style=for-the-badge"/>
  </a>
  <img src="https://img.shields.io/badge/Python-3.12+-blue?style=for-the-badge&logo=python"/>
  <img src="https://img.shields.io/badge/Tkinter-GUI-green?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Offline-Ready-purple?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Status-Active-success?style=for-the-badge"/>
</p>

---

## 🧠 Overview

Time Synchronizer is a lightweight desktop utility developed for DRDO telemetry environments. It receives real-time ATD (Absolute Time Data) and CDT (Count Down Time) from the Timing Department via UDP and ensures precise system time synchronization.

Designed for offline and secure environments, it provides accurate time tracking, drift monitoring, and optional relay functionality across multiple systems.

---

## ✨ Features

🚀 **Core Functionality**

* ⏱ Receive real-time ATD & CDT packets
* 🖥 Display high-precision system clock
* 📊 Calculate system time offset

⚙️ **Synchronization**

* 🔄 One-click system time sync
* 📉 Drift detection with visual indicators
* 🌐 UTC & IST mode support

📡 **Networking**

* 📡 Relay timing packets to multiple systems
* 🔌 UDP-based lightweight communication

🎨 **User Experience**

* 🎨 Neon-themed modern UI
* 📊 Real-time updates (20 Hz)
* ⚡ Fast and responsive interface

---

## ⚙️ Requirements

### 💻 Software

* Python 3.12+
* Windows OS (Administrator required for time sync)

### 📦 Libraries

* tkinter (built-in)

---

## ⚙️ How It Works

```mermaid
flowchart LR
A[Timing Department] --> B[Send ATD/CDT via UDP]
B --> C[Time Sync App]
C --> D[Display & Calculate Offset]
D --> E[Sync System Clock]
E --> F[Optional Relay to Other PCs]
```

---

## 🔄 Workflow

### 🛰 Timing Input

* Receive ATD & CDT packets
* Parse and validate data

### 💻 Processing

* Convert ATD to UTC/IST
* Calculate system offset

### 🖥 Output

* Display real-time data
* Sync system clock
* Relay to other systems

---

## 🎯 Use Case

Ideal for mission-critical environments requiring precise timing:

* 🔐 DRDO / Defense telemetry systems
* 🛰 Ground station synchronization
* 🧪 Offline or air-gapped networks

Ensures all connected systems operate on a unified and accurate time reference.

---

## 👨‍💻 Author

<p align="center">
  <b>Chiranjib Kar</b><br>
</p>

---

## 📜 License & Usage

This project is licensed under **CBtronix Labs Source License v2.0 (CBLSL v2.0)**.

### ✅ You are allowed to:

* Use the software for personal or commercial purposes  
* Run and distribute the software in its original form  
* Modify or alter the source code
  
### ❌ You are NOT allowed to:

* Redistribute modified versions  
* Rebrand or sell this software as your own  

### ⚠️ Note:

This is **not fully open-source**. The source is shared with restrictions.

See [LICENSE](./LICENSE) for full terms.

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:7c3cff,100:00f5ff&height=100&section=footer"/>
</p>
