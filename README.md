# 🎮 Rock Paper Scissors – Smart Arena

A feature-rich desktop-based Rock Paper Scissors game developed using **Python and Tkinter**. The project combines traditional gameplay with an Adaptive AI opponent, multiple game modes, statistics, achievements, and an interactive graphical user interface.

## 📌 Project Overview

Rock Paper Scissors – Smart Arena is an interactive game where players can compete against the computer or another player. The application includes an Adaptive AI system that analyzes previous player moves and uses patterns to predict future moves.

The main objective is to make the traditional Rock Paper Scissors game more interactive, intelligent, and engaging.

## ✨ Features

- 🎲 **Normal Mode:** Play against a computer that selects moves randomly.
- 🧠 **Adaptive Mode:** Play against an AI that learns from previous moves and predicts player patterns.
- 👥 **Two Player Mode:** Play with another person on the same computer.
- 🏆 **Multiple Match Lengths:** Choose Best of 3, 5, 7, or 9.
- ⏱️ **Timer Challenge:** Make your move before the countdown ends.
- ⚡ **Quick Reveal:** Skip the countdown and reveal the result immediately.
- 📊 **Statistics Dashboard:** View wins, losses, rounds, streaks, and move statistics.
- 🥇 **Leaderboard:** Track player performance.
- 🎖️ **Achievements:** Unlock achievements by reaching gameplay milestones.
- 🔊 **Sound Effects:** Audio feedback for different game outcomes.
- 🎨 **Interactive GUI:** Animated interface, scoreboards, charts, and result screens.
- 💾 **Data Persistence:** Save player statistics using JSON.

## 🧠 Adaptive AI – How It Works

The Adaptive AI uses a history-based prediction algorithm.

1. It stores the player's previous moves.
2. It tracks how frequently each move is played.
3. It identifies patterns involving the last one or two moves.
4. It predicts the player's next move using the stored patterns.
5. It selects the move that defeats the predicted move.
6. It sometimes makes a random move to introduce unpredictability.

**Example:**

If the player frequently chooses Rock after choosing Scissors, the AI can identify this pattern and choose Paper to defeat the predicted Rock.

The AI is based on rule-based learning and historical patterns, rather than a separately trained machine learning model.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Tkinter | Graphical User Interface |
| JSON | Saving and loading statistics |
| Random | Random computer moves |
| Threading | Background sound effects |
| Counter | Counting move frequencies |
| Defaultdict | Managing move patterns |
| Pathlib | File path management |
| Winsound | Sound effects on Windows |

## 📂 Project Structure

```text
Python Project/
│
├── rock_paper_scissors.py
└── README.md
```

The game automatically creates its statistics file when required.

## ⚙️ Installation and Execution

### Requirements

- Python 3.10 or later recommended
- Tkinter
- Windows for the optional Winsound audio effects

### Steps to Run

1. Clone the repository:

```bash
git clone https://github.com/Anshika-2322/Rock-Paper-Scissor-Game-.git
```

2. Open the project folder:

```bash
cd Rock-Paper-Scissor-Game-
```

3. Run the Python file:

```bash
python rock_paper_scissors.py
```

## 🎯 Learning Outcomes

Through this project, the following concepts were implemented:

- Python Object-Oriented Programming
- GUI development using Tkinter
- Conditional statements and loops
- Functions and modular programming
- Dictionaries, lists, and collections
- Pattern recognition and prediction logic
- File handling using JSON
- Event handling and keyboard bindings
- Timers and animations using Tkinter's `after()` method
- Basic data visualization and statistics

## 🚀 Future Enhancements

- Implement machine learning-based move prediction.
- Add online multiplayer functionality.
- Introduce difficulty levels for the AI.
- Add player accounts and cloud-based leaderboards.
- Improve statistical analysis and gameplay insights.

## 👩‍💻 Developer

**Anshika Tiwari**

B.Tech – Computer Science and Engineering  
Specialization: Data Science and Machine Learning

## 📜 License

This project is developed for educational and academic purposes.