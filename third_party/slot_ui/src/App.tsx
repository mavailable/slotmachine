import React, { useEffect, useState } from 'react';

interface Message {
  t: string;
  state?: string;
  value?: number;
  reels?: string[];
  win?: number;
  pattern?: string;
  code?: string;
  message?: string;
  locks?: number[];
}

function App() {
  const [state, setState] = useState<string>('waiting_tag');
  const [credit, setCredit] = useState<number>(0);
  const [reels, setReels] = useState<string[]>(['', '', '', '', '']);
  const [win, setWin] = useState<number | null>(null);
  const [pattern, setPattern] = useState<string | null>(null);
  const [locked, setLocked] = useState<Set<number>>(new Set());

  useEffect(() => {
    const ws = new WebSocket(`ws://${window.location.host}/ws`);
    ws.onmessage = (event) => {
      const msg: Message = JSON.parse(event.data);
      switch (msg.t) {
        case 'state':
          if (msg.state) setState(msg.state);
          break;
        case 'credit':
          if (msg.value !== undefined) setCredit(msg.value);
          break;
        case 'spin_update':
          if (msg.reels) setReels(msg.reels);
          break;
        case 'spin_result':
          setWin(msg.win ?? 0);
          setPattern(msg.pattern ?? null);
          break;
        case 'error':
          alert(msg.message || 'Erreur');
          break;
        case 'locks':
          setLocked(new Set(msg.value as any));
          break;
        default:
          break;
      }
    };
    ws.onopen = () => {
      console.log('WebSocket connected');
    };
    ws.onclose = () => {
      console.log('WebSocket disconnected');
    };
    const keyHandler = (e: KeyboardEvent) => {
      if (e.code === 'Space') {
        ws.send(JSON.stringify({ t: 'start_pressed' }));
      }
      if (e.key >= '1' && e.key <= '5') {
        const reel = parseInt(e.key, 10);
        ws.send(JSON.stringify({ t: 'lock_reel', reel }));
      }
    };
    window.addEventListener('keydown', keyHandler);
    return () => {
      ws.close();
      window.removeEventListener('keydown', keyHandler);
    };
  }, []);

  const toggleLock = (i: number) => {
    const ws = new WebSocket(`ws://${window.location.host}/ws`);
    ws.onopen = () => {
      ws.send(JSON.stringify({ t: 'lock_reel', reel: i + 1 }));
      ws.close();
    };
  };

  return (
    <div style={{ padding: '1rem', fontFamily: 'sans-serif' }}>
      <h1>Machine à sous</h1>
      <p>État : {state}</p>
      <p>Crédit : {credit}</p>
      <div style={{ display: 'flex', gap: '1rem', fontSize: '2rem' }}>
        {reels.map((sym, idx) => (
          <div
            key={idx}
            style={{
              padding: '0.5rem',
              border: '2px solid',
              borderColor: locked.has(idx) ? 'red' : '#ccc',
              borderRadius: '0.5rem',
              cursor: 'pointer',
            }}
            onClick={() => toggleLock(idx)}
          >
            {sym || '❓'}
          </div>
        ))}
      </div>
      {state === 'waiting_start' && (
        <button
          onClick={() => {
            const ws = new WebSocket(`ws://${window.location.host}/ws`);
            ws.onopen = () => {
              ws.send(JSON.stringify({ t: 'start_pressed' }));
              ws.close();
            };
          }}
          style={{ marginTop: '1rem', padding: '0.5rem 1rem', fontSize: '1rem' }}
        >
          Start
        </button>
      )}
      {win !== null && (
        <p>
          Résultat : {pattern || 'aucun'} – gain : {win}
        </p>
      )}
      <p style={{ marginTop: '2rem', fontSize: '0.8rem' }}>
        Appuyez sur <kbd>Espace</kbd> pour lancer et <kbd>1…5</kbd> pour
        verrouiller les rouleaux.
      </p>
    </div>
  );
}

export default App;