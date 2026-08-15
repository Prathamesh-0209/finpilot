document.querySelectorAll('.task-toggle').forEach((button) => {
  button.addEventListener('click', async () => {
    const response = await fetch(button.dataset.url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    });
    if (!response.ok) return;
    const data = await response.json();
    const taskItem = button.closest('.task-item');
    const completed = data.status === 'Completed';
    taskItem.classList.toggle('completed', completed);
    button.textContent = completed ? '✓' : '';
  });
});

const timerDisplay = document.getElementById('timerDisplay');

if (timerDisplay) {
  const settingsKey = 'finpilot-pomodoro-settings';
  const stateKey = 'finpilot-pomodoro-state';
  const inputs = {
    focus: document.getElementById('focusMinutes'),
    shortBreak: document.getElementById('shortBreakMinutes'),
    longBreak: document.getElementById('longBreakMinutes')
  };
  const elements = {
    display: timerDisplay,
    mode: document.getElementById('timerMode'),
    status: document.getElementById('timerStatus'),
    start: document.getElementById('timerStart'),
    reset: document.getElementById('timerReset'),
    skip: document.getElementById('timerSkip'),
    count: document.getElementById('pomodoroCount')
  };
  const completionAudio = document.getElementById('completionAudio');
  const musicVolume = document.getElementById('musicVolume');
  const musicVolumeValue = document.getElementById('musicVolumeValue');
  const previewMusic = document.getElementById('previewMusic');
  let intervalId;
  let state = { mode: 'focus', secondsLeft: 25 * 60, completedFocus: 0, isRunning: false, endTime: null };

  const durations = () => ({
    focus: Math.max(1, Number(inputs.focus.value) || 25) * 60,
    shortBreak: Math.max(1, Number(inputs.shortBreak.value) || 5) * 60,
    longBreak: Math.max(1, Number(inputs.longBreak.value) || 15) * 60
  });

  const save = () => {
    localStorage.setItem(settingsKey, JSON.stringify({ focus: inputs.focus.value, shortBreak: inputs.shortBreak.value, longBreak: inputs.longBreak.value }));
    localStorage.setItem(stateKey, JSON.stringify(state));
  };

  const render = () => {
    const minutes = Math.floor(state.secondsLeft / 60);
    const seconds = state.secondsLeft % 60;
    const names = { focus: 'Focus session', shortBreak: 'Short break', longBreak: 'Long break' };
    elements.display.textContent = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    elements.mode.textContent = names[state.mode];
    elements.status.textContent = state.isRunning ? 'Timer running' : 'Ready when you are';
    elements.start.textContent = state.isRunning ? 'Pause' : 'Start';
    elements.count.textContent = state.completedFocus;
    document.title = `${elements.display.textContent} | ${names[state.mode]} | FinPilot`;
  };

  const stop = () => {
    clearInterval(intervalId);
    intervalId = undefined;
    state.isRunning = false;
    state.endTime = null;
  };

  const changeMode = (mode) => {
    state.mode = mode;
    state.secondsLeft = durations()[mode];
    state.endTime = null;
  };

  const playCompletionMusic = () => {
    if (!completionAudio.src) return;
    completionAudio.currentTime = 0;
    completionAudio.play().catch(() => {
      elements.status.textContent = 'Click Preview music once to allow completion music.';
    });
  };

  const finishSession = () => {
    stop();
    playCompletionMusic();
    if (state.mode === 'focus') {
      state.completedFocus += 1;
      changeMode(state.completedFocus % 4 === 0 ? 'longBreak' : 'shortBreak');
      elements.status.textContent = state.mode === 'longBreak' ? 'Great work — take a long break!' : 'Focus complete — take a short break!';
    } else {
      changeMode('focus');
      elements.status.textContent = 'Break complete — ready to focus?';
    }
    save();
    render();
  };

  const tick = () => {
    state.secondsLeft = Math.max(0, Math.ceil((state.endTime - Date.now()) / 1000));
    if (state.secondsLeft === 0) finishSession();
    else { save(); render(); }
  };

  const start = () => {
    state.isRunning = true;
    state.endTime = Date.now() + state.secondsLeft * 1000;
    intervalId = setInterval(tick, 250);
    save();
    render();
  };

  const load = () => {
    try {
      const savedSettings = JSON.parse(localStorage.getItem(settingsKey));
      if (savedSettings) Object.entries(savedSettings).forEach(([key, value]) => { if (inputs[key]) inputs[key].value = value; });
      const savedState = JSON.parse(localStorage.getItem(stateKey));
      if (savedState) state = { ...state, ...savedState };
      if (state.isRunning && state.endTime) {
        state.secondsLeft = Math.max(0, Math.ceil((state.endTime - Date.now()) / 1000));
        if (state.secondsLeft) intervalId = setInterval(tick, 250);
        else finishSession();
      }
    } catch (error) {
      localStorage.removeItem(settingsKey);
      localStorage.removeItem(stateKey);
    }
    render();
  };

  elements.start.addEventListener('click', () => { if (state.isRunning) { stop(); save(); render(); } else start(); });
  elements.reset.addEventListener('click', () => { stop(); changeMode(state.mode); save(); render(); });
  elements.skip.addEventListener('click', finishSession);
  Object.values(inputs).forEach((input) => input.addEventListener('change', () => { if (!state.isRunning) { changeMode(state.mode); } save(); render(); }));
  musicVolume.addEventListener('input', () => {
    completionAudio.volume = Number(musicVolume.value) / 100;
    musicVolumeValue.textContent = `${musicVolume.value}%`;
  });
  previewMusic.addEventListener('click', () => {
    completionAudio.currentTime = 0;
    completionAudio.play();
  });
  completionAudio.volume = Number(musicVolume.value) / 100;
  load();
}
