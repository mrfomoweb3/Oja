// Ọjà's world for the film: the "Open Field" brand tokens (apps/web DESIGN.md), the real mark, an Android phone
// running a faithful Telegram rebuild, and the Live Board's buyer card. Everything is driven by the frame.
import React from 'react';
import { Img, staticFile, useCurrentFrame } from 'remotion';
import { approach, at, clamp, ease, fonts, Icon, Marker, mix, rand, settle } from '../../kit';

export const C = {
  field: '#f3f5ef',
  surface: '#ffffff',
  surface2: '#f0f2ec',
  line: '#e1e5dc',
  ink: '#10261a',
  mute: '#4a5a50',
  faint: '#6b7a70',
  lime: '#c9f158',
  lime2: '#b8e23f',
  limeInk: '#1d3a0c',
  leaf: '#12452b',
  leaf2: '#195a39',
  alert: '#b3261e',
  tomato: '#d8402c',
} as const;

export const sans = fonts.noto;
export const serif = fonts.notoSerif;
export const shadowCard = '0 1px 2px rgba(16,38,26,0.06), 0 8px 24px -12px rgba(16,38,26,0.18)';
export const shadowFloat = '0 2px 6px rgba(16,38,26,0.08), 0 30px 60px -24px rgba(16,38,26,0.35)';

/** The Ọjà mark, exactly as apps/web/components/site/Brand.tsx draws it. */
export const OjaMark: React.FC<{ size: number; style?: React.CSSProperties }> = ({ size, style }) => (
  <svg width={size} height={size} viewBox="0 0 64 64" style={{ display: 'block', flexShrink: 0, ...style }}>
    <rect width="64" height="64" rx="16" fill="#c9f158" />
    <circle cx="32" cy="27" r="14" fill="none" stroke="#12452b" strokeWidth="7" />
    <circle cx="32" cy="51.5" r="4.5" fill="#12452b" />
  </svg>
);

/** Mark + wordmark, the web header's lockup (22 px wordmark at weight 600, -0.02 em), scaled by `size` (mark px). */
export const Wordmark: React.FC<{ size: number; color?: string }> = ({ size, color = C.ink }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: size * 0.32 }}>
    <OjaMark size={size} />
    <span style={{ fontFamily: sans, fontWeight: 600, fontSize: size * 0.78, letterSpacing: '-0.02em', color, lineHeight: 1 }}>Ọjà</span>
  </div>
);

// ---------------------------------------------------------------- Telegram (Android, light theme)

const TG = {
  header: '#517da2',
  wall: '#d7e3c9',
  inBg: '#ffffff',
  outBg: '#effedd',
  time: '#8b9a86',
  timeOut: '#62ac55',
  link: '#3a87c9',
  playIn: '#4f9bd9',
  playOut: '#62b85a',
  btn: 'rgba(56, 84, 52, 0.42)',
  mic: '#4f9bd9',
} as const;

export type ChatMsg = {
  at: number;
  dir: 'in' | 'out';
  text?: React.ReactNode;
  /** a voice message: plays (the waveform fills) from `play` for `len` frames */
  voice?: { dur: string; play?: number; len?: number; seed?: number };
  image?: { src: string; w: number; h: number };
  /** inline keyboard under the bubble; `press` = [index, frame] */
  buttons?: string[];
  press?: [number, number];
  time?: string;
};

const Ripple: React.FC<{ at: number; color?: string }> = ({ at: t, color = 'rgba(255,255,255,0.45)' }) => {
  const f = useCurrentFrame();
  if (f < t || f > t + 22) return null;
  const p = approach(f, t, 4);
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', borderRadius: 'inherit', pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute', left: '50%', top: '50%', width: 260, height: 260, marginLeft: -130, marginTop: -130,
          borderRadius: '50%', background: color, transform: `scale(${0.1 + 0.9 * p})`, opacity: 1 - at(f, t + 6, 16, ease.linear),
        }}
      />
    </div>
  );
};

/** A finger touch on glass: a soft disc that lands and lifts (a phone has a touch, never a cursor). */
export const Touch: React.FC<{ at: number; size?: number }> = ({ at: t, size = 70 }) => {
  const f = useCurrentFrame();
  if (f < t - 6 || f > t + 18) return null;
  const down = approach(f, t - 6, 2.5);
  const up = at(f, t + 6, 12, ease.out);
  return (
    <div
      style={{
        position: 'absolute', left: '50%', top: '50%', width: size, height: size, marginLeft: -size / 2, marginTop: -size / 2,
        borderRadius: '50%', background: 'rgba(16,38,26,0.18)', border: '2px solid rgba(255,255,255,0.7)',
        transform: `scale(${mix(down, 1.5, 1) * mix(up, 1, 1.25)})`, opacity: down * (1 - up), pointerEvents: 'none',
      }}
    />
  );
};

const Wave: React.FC<{ seed: number; p: number; on: string; off: string; n?: number }> = ({ seed, p, on, off, n = 34 }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 2.5, height: 30 }}>
    {Array.from({ length: n }, (_, i) => {
      const h = 5 + Math.round(22 * Math.pow(rand(seed * 97 + i * 13), 1.4) * (0.55 + 0.45 * Math.sin((i / n) * Math.PI)));
      return <div key={i} style={{ width: 3.5, height: h, borderRadius: 2, background: i / n < p ? on : off }} />;
    })}
  </div>
);

const Tick: React.FC<{ out: boolean; time: string }> = ({ out, time }) => (
  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 14, color: out ? TG.timeOut : TG.time, marginLeft: 10, float: 'right', marginTop: 8, lineHeight: 1 }}>
    {time}
    {out && <Icon name="CheckCheck" size={17} color={TG.timeOut} stroke={2.2} />}
  </span>
);

const Bubble: React.FC<{ m: ChatMsg }> = ({ m }) => {
  const f = useCurrentFrame();
  const out = m.dir === 'out';
  const time = m.time ?? '09:41';
  const playP = m.voice?.play !== undefined ? clamp((f - m.voice.play) / (m.voice.len ?? 1)) : 0;
  const playing = m.voice?.play !== undefined && f >= m.voice.play && f < m.voice.play + (m.voice.len ?? 0);
  const bubble: React.CSSProperties = {
    position: 'relative', maxWidth: m.image ? 312 : 330, padding: m.image ? 4 : '9px 13px 8px', borderRadius: 18,
    borderBottomRightRadius: out ? 6 : 18, borderBottomLeftRadius: out ? 18 : 6,
    background: out ? TG.outBg : TG.inBg, boxShadow: '0 1px 1.5px rgba(0,0,0,0.13)', color: '#000',
    fontFamily: sans, fontSize: 19.5, lineHeight: 1.34, whiteSpace: 'pre-wrap',
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: out ? 'flex-end' : 'flex-start', padding: '4px 12px' }}>
      <div style={bubble}>
        {m.voice && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '2px 2px 0' }}>
            <div style={{ width: 46, height: 46, borderRadius: 23, background: out ? TG.playOut : TG.playIn, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
              <Icon name={playing ? 'Pause' : 'Play'} size={22} color="#fff" stroke={0} style={{ fill: '#fff', marginLeft: playing ? 0 : 3 }} />
            </div>
            <div>
              <Wave seed={m.voice.seed ?? 3} p={playP} on={out ? TG.playOut : TG.playIn} off={out ? '#b9dfae' : '#c6d9ea'} />
              <div style={{ fontSize: 14, color: out ? TG.timeOut : TG.time, marginTop: 2 }}>
                {playing ? `0:${String(Math.floor((f - (m.voice.play ?? 0)) / 30)).padStart(2, '0')}` : m.voice.dur}
              </div>
            </div>
            <Tick out={out} time={time} />
          </div>
        )}
        {m.image && (
          <div style={{ position: 'relative' }}>
            <Img src={staticFile(m.image.src)} style={{ width: 304, height: (304 * m.image.h) / m.image.w, display: 'block', borderRadius: 14, objectFit: 'cover' }} />
            <span style={{ position: 'absolute', right: 8, bottom: 8, background: 'rgba(0,0,0,0.45)', color: '#fff', fontSize: 13, borderRadius: 9, padding: '2px 7px' }}>{time}</span>
          </div>
        )}
        {m.text && !m.voice && (
          <>
            {m.text}
            <Tick out={out} time={time} />
          </>
        )}
      </div>
      {m.buttons && (
        <div style={{ display: 'flex', gap: 6, marginTop: 5, width: 330 }}>
          {m.buttons.map((b, i) => {
            const pressed = m.press && m.press[0] === i && f >= m.press[1];
            return (
              <div key={i} style={{ position: 'relative', flex: 1, height: 44, borderRadius: 10, background: pressed && f < (m.press?.[1] ?? 0) + 10 ? 'rgba(40,64,38,0.62)' : TG.btn, color: '#fff', fontFamily: sans, fontSize: 18.5, fontWeight: 560, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
                {b}
                {m.press && m.press[0] === i && <Ripple at={m.press[1]} />}
                {m.press && m.press[0] === i && <Touch at={m.press[1]} />}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

/** One message arriving: it grows its room from the bottom (older messages rise) and rides up into place. */
const Arriving: React.FC<{ m: ChatMsg }> = ({ m }) => {
  const f = useCurrentFrame();
  const p = settle(f, m.at, 4);
  const room = approach(f, m.at, 3.5);
  return (
    <div style={{ maxHeight: room * 900, overflow: 'visible' }}>
      <div style={{ transform: `translateY(${(1 - p) * 26}px) scale(${mix(p, 0.94, 1)})`, transformOrigin: m.dir === 'out' ? '100% 100%' : '0% 100%', opacity: clamp(p * 2) }}>
        <Bubble m={m} />
      </div>
    </div>
  );
};

export const SCREEN = { w: 412, h: 892 } as const;

const StatusBar: React.FC<{ dark?: boolean }> = ({ dark }) => {
  const c = dark ? '#000' : '#fff';
  return (
    <div style={{ height: 34, display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 22px', color: c, fontFamily: sans, fontSize: 16, fontWeight: 600 }}>
      <span>9:41</span>
      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
        <Icon name="Signal" size={17} color={c} stroke={2.4} />
        <Icon name="Wifi" size={17} color={c} stroke={2.4} />
        <Icon name="BatteryMedium" size={20} color={c} stroke={2} />
      </div>
    </div>
  );
};

/** Telegram's chat list, Ọjà pinned at the top; `tapAt` presses its row. */
export const TgHome: React.FC<{ tapAt: number }> = ({ tapAt }) => {
  const rows = [
    { name: 'Ọjà', bot: true, msg: 'An gama! Aiko da murya duk lokacin da kake da abin sayarwa…', time: '09:12', pin: true },
    { name: 'Hajiya Aisha', msg: 'Ina kwana? Kasuwa gobe?', time: '08:47', colors: ['#e8a85a', '#d9794a'] },
    { name: 'Manoman Zaria', msg: 'Sani: Ruwan sama ya zo da wuri bana', time: '07:30', colors: ['#6cb36a', '#3f8f52'] },
    { name: 'Abdullahi', msg: 'To, sai anjima', time: 'Yesterday', colors: ['#7a9be0', '#4f73c8'] },
    { name: 'Ibrahim Garba', msg: 'Voice message', time: 'Yesterday', colors: ['#c58ad6', '#9b5fb5'] },
  ];
  return (
    <div style={{ position: 'absolute', inset: 0, background: '#fff' }}>
      <div style={{ background: TG.header }}>
        <StatusBar />
        <div style={{ height: 60, display: 'flex', alignItems: 'center', gap: 22, padding: '0 20px', color: '#fff', fontFamily: sans }}>
          <Icon name="Menu" size={26} color="#fff" />
          <span style={{ fontSize: 22, fontWeight: 600, flex: 1 }}>Telegram</span>
          <Icon name="Search" size={24} color="#fff" />
        </div>
      </div>
      {rows.map((r, i) => (
        <div key={i} style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: 14, padding: '12px 16px', fontFamily: sans, overflow: 'hidden' }}>
          {i === 0 && <Ripple at={tapAt} color="rgba(0,0,0,0.08)" />}
          {r.bot ? (
            <div style={{ width: 58, height: 58, borderRadius: 29, overflow: 'hidden', flexShrink: 0 }}>
              <OjaMark size={58} style={{ borderRadius: 29 }} />
            </div>
          ) : (
            <div style={{ width: 58, height: 58, borderRadius: 29, background: `linear-gradient(${r.colors?.[0]}, ${r.colors?.[1]})`, color: '#fff', fontSize: 23, fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
              {r.name.split(' ').map((w) => w[0]).join('').slice(0, 2)}
            </div>
          )}
          <div style={{ flex: 1, minWidth: 0, borderBottom: i < rows.length - 1 ? '1px solid #eceff1' : 'none', paddingBottom: 12, marginBottom: -12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: 19.5, fontWeight: 600, color: '#000' }}>
                {r.name}
                {r.bot && <span style={{ fontSize: 13, fontWeight: 500, color: TG.time, marginLeft: 8 }}>bot</span>}
              </span>
              <span style={{ fontSize: 14, color: TG.time }}>{r.time}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginTop: 3 }}>
              <span style={{ fontSize: 17, color: '#7d8a90', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.msg}</span>
              {r.pin && <Icon name="Pin" size={17} color="#a3adb3" />}
            </div>
          </div>
          {i === 0 && <Touch at={tapAt} />}
        </div>
      ))}
      <div style={{ position: 'absolute', right: 20, bottom: 28, width: 62, height: 62, borderRadius: 31, background: TG.playIn, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 4px 10px rgba(0,0,0,0.22)' }}>
        <Icon name="Pencil" size={26} color="#fff" />
      </div>
    </div>
  );
};

/** The Ọjà chat. `rec` shows the hold-to-record state (Telegram's big mic) between its frames. */
export const TgChat: React.FC<{
  msgs: ChatMsg[];
  rec?: [number, number];
  /** a reply keyboard with the 📞 contact button from this frame, pressed at the second */
  phoneKey?: [number, number];
  /** text being typed in the input bar: [text, startFrame, sentFrame] */
  typing?: [string, number, number];
}> = ({ msgs, rec, phoneKey, typing }) => {
  const f = useCurrentFrame();
  const shown = msgs.filter((m) => f >= m.at);
  const recording = rec && f >= rec[0] && f < rec[1];
  const recT = rec ? Math.max(0, f - rec[0]) / 30 : 0;
  const keyOn = phoneKey && f >= phoneKey[0];
  const typed = typing && f >= typing[1] && f < typing[2] ? typing[0].slice(0, Math.ceil(clamp((f - typing[1]) / 10) * typing[0].length)) : '';
  return (
    <div style={{ position: 'absolute', inset: 0, background: TG.wall, display: 'flex', flexDirection: 'column' }}>
      <div style={{ background: TG.header, flexShrink: 0, boxShadow: '0 1px 3px rgba(0,0,0,0.2)', zIndex: 2 }}>
        <StatusBar />
        <div style={{ height: 62, display: 'flex', alignItems: 'center', gap: 14, padding: '0 14px', color: '#fff', fontFamily: sans }}>
          <Icon name="ArrowLeft" size={26} color="#fff" />
          <div style={{ width: 44, height: 44, borderRadius: 22, overflow: 'hidden' }}>
            <OjaMark size={44} />
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 20.5, fontWeight: 600, lineHeight: 1.15 }}>Ọjà</div>
            <div style={{ fontSize: 15, opacity: 0.75 }}>bot</div>
          </div>
          <Icon name="Phone" size={23} color="#fff" />
          <Icon name="EllipsisVertical" size={23} color="#fff" />
        </div>
      </div>
      <div
        style={{
          flex: 1, minHeight: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', paddingBottom: 6,
          backgroundImage: 'radial-gradient(rgba(70,100,60,0.10) 1.5px, transparent 1.6px)', backgroundSize: '22px 22px',
        }}
      >
        {shown.map((m, i) => (
          <Arriving key={i} m={m} />
        ))}
      </div>
      <div style={{ flexShrink: 0, background: '#fff', height: 62, display: 'flex', alignItems: 'center', gap: 14, padding: '0 16px', fontFamily: sans, position: 'relative' }}>
        {recording ? (
          <>
            <div style={{ width: 12, height: 12, borderRadius: 6, background: '#e0473c', opacity: 0.55 + 0.45 * Math.cos(f / 5) }} />
            <span style={{ fontSize: 19, color: '#000', fontVariantNumeric: 'tabular-nums' }}>
              0:{String(Math.floor(recT)).padStart(2, '0')},{String(Math.floor((recT % 1) * 10))}
            </span>
            <span style={{ fontSize: 17, color: TG.time, marginLeft: 26 }}>‹ Slide to cancel</span>
          </>
        ) : (
          <>
            <Icon name="Smile" size={26} color="#8a969c" />
            <span style={{ flex: 1, fontSize: 19, color: typed ? '#000' : '#9aa5ab' }}>{typed || 'Message'}</span>
            <Icon name="Paperclip" size={25} color="#8a969c" />
            <Icon name={typed ? 'SendHorizontal' : 'Mic'} size={26} color={typed ? TG.mic : '#8a969c'} />
          </>
        )}
        {rec && f >= rec[0] - 4 && f < rec[1] + 8 && (
          <div
            style={{
              position: 'absolute', right: -14, top: -34, width: 116, height: 116, borderRadius: 58, background: TG.mic,
              display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 6px 18px rgba(30,90,150,0.35)',
              transform: `scale(${(f < rec[1] ? approach(f, rec[0] - 4, 3) : 1 - approach(f, rec[1], 2.5)) * (1 + 0.05 * Math.sin(f / 4.5))})`,
            }}
          >
            <Icon name="Mic" size={44} color="#fff" />
            <Touch at={rec[0]} size={90} />
          </div>
        )}
      </div>
      {keyOn && (
        <div style={{ flexShrink: 0, background: '#eef1f3', height: 74 * approach(f, phoneKey[0], 4), overflow: 'hidden', padding: '0 8px', display: 'flex', alignItems: 'center' }}>
          <div style={{ position: 'relative', flex: 1, height: 54, borderRadius: 8, background: '#fff', boxShadow: '0 1px 1px rgba(0,0,0,0.15)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 26, overflow: 'hidden' }}>
            <Icon name="Phone" size={26} color="#3a87c9" />
            <Ripple at={phoneKey[1]} color="rgba(0,0,0,0.08)" />
            <Touch at={phoneKey[1]} />
          </div>
        </div>
      )}
    </div>
  );
};

/** A small Android phone: dark body, punch-hole camera, the screen inside. 440 x 920 at scale 1. */
export const Phone: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: 'relative', width: 440, height: 920, borderRadius: 58, background: '#1b1d1f', padding: 14, boxShadow: '0 2px 0 1px #2c2f33 inset, 0 40px 80px -30px rgba(16,38,26,0.55), 0 12px 30px -12px rgba(16,38,26,0.35)' }}>
    <div style={{ position: 'relative', width: SCREEN.w, height: SCREEN.h, borderRadius: 45, overflow: 'hidden', background: '#000' }}>
      {children}
      <div style={{ position: 'absolute', top: 11, left: '50%', marginLeft: -7, width: 14, height: 14, borderRadius: 7, background: '#0b0c0d', zIndex: 5 }} />
    </div>
    <div style={{ position: 'absolute', right: -4, top: 210, width: 5, height: 90, borderRadius: 3, background: '#2a2d31' }} />
    <div style={{ position: 'absolute', right: -4, top: 330, width: 5, height: 56, borderRadius: 3, background: '#2a2d31' }} />
  </div>
);

// ---------------------------------------------------------------- Live Board buyer card (apps/web BuyerCard.tsx)

export type Line = { at: number; dir: 'in' | 'out'; text: string; gloss?: string; mark?: string; markAt?: number; buttons?: string[]; press?: number };
export type Thread = {
  name: string;
  lang: string;
  code: string;
  place: string;
  lines: Line[];
  status: [number, string][];
  best: [number, number][];
  lead?: [number, number];
  won?: number;
  out?: number;
};

const naira = (n: number) => `₦${n.toLocaleString('en-NG')}`;

const MarkText: React.FC<{ text: string; mark?: string; markAt?: number }> = ({ text, mark, markAt = 0 }) => {
  if (!mark || !text.includes(mark)) return <>{text}</>;
  const [a, b] = text.split(mark);
  return (
    <>
      {a}
      <Marker start={markAt} color={C.lime} dur={12} inset="0.02em -0.08em">
        {mark}
      </Marker>
      {b}
    </>
  );
};

export const BuyerCard: React.FC<{ t: Thread; w: number; h: number; zoomText?: number; guardAt?: number; ledgerAt?: number }> = ({ t, w, h, guardAt, ledgerAt }) => {
  const f = useCurrentFrame();
  const won = t.won !== undefined && f >= t.won;
  const out = t.out !== undefined && f >= t.out;
  const lead = !won && !out && t.lead !== undefined && f >= t.lead[0] && f < t.lead[1];
  const status = [...t.status].reverse().find(([a]) => f >= a)?.[1] ?? '';
  const best = [...t.best].reverse().find(([a]) => f >= a)?.[1];
  const lines = t.lines.filter((l) => f >= l.at).slice(-3);
  const wonP = won ? settle(f, t.won ?? 0, 6) : 0;
  const bg = won ? C.leaf : out ? C.surface2 : C.surface;
  const mute = won ? 'rgba(255,255,255,0.75)' : C.mute;
  const faint = won ? 'rgba(255,255,255,0.7)' : C.faint;
  return (
    <div
      style={{
        position: 'relative', width: w, height: h, borderRadius: 22, padding: 18, boxSizing: 'border-box', display: 'flex', flexDirection: 'column',
        background: bg, color: won ? '#fff' : C.ink, fontFamily: sans,
        boxShadow: won || lead ? `${lead ? `0 0 0 3px ${C.lime2}, ` : ''}${shadowFloat}` : out ? 'none' : shadowCard,
        transform: `scale(${1 + 0.02 * wonP})`,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <span style={{ fontSize: 21, fontWeight: 600, letterSpacing: '-0.01em' }}>{t.name}</span>
        {lead || won ? (
          <span style={{ background: C.lime, color: C.limeInk, borderRadius: 999, padding: '3px 11px', fontSize: 15, fontWeight: 600 }}>{won ? 'Winner' : 'Leading'}</span>
        ) : (
          <span style={{ background: out ? C.surface : C.surface2, borderRadius: 999, padding: '3px 11px', fontSize: 15, fontWeight: 600 }}>{t.code}</span>
        )}
      </div>
      <div style={{ fontSize: 16, color: mute, marginTop: 2 }}>
        {t.lang} · {t.place} · simulated
      </div>
      <div style={{ flex: 1, minHeight: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', gap: 10, marginTop: 10 }}>
        {lines.map((l, i) => {
          const p = settle(f, l.at, 4);
          return (
            <div key={`${l.at}-${i}`} style={{ transform: `translateY(${(1 - p) * 18}px)`, opacity: clamp(p * 2), maxHeight: approach(f, l.at, 3) * 400 }}>
              <div style={{ fontSize: 14.5, fontWeight: 500, color: faint }}>{l.dir === 'out' ? 'Ọjà' : t.name}</div>
              <div
                style={{
                  marginTop: 2, borderRadius: 12, padding: '7px 11px', fontSize: 17.5, lineHeight: 1.34,
                  background: won ? 'rgba(255,255,255,0.1)' : l.dir === 'out' ? (out ? C.surface : C.surface2) : 'transparent',
                  border: l.dir === 'in' && !won ? `1px solid ${C.line}` : '1px solid transparent',
                }}
              >
                <MarkText text={l.text} mark={l.mark} markAt={l.markAt} />
              </div>
              {l.gloss && <div style={{ fontSize: 15, fontStyle: 'italic', color: mute, padding: '3px 11px 0', lineHeight: 1.3 }}>{l.gloss}</div>}
              {l.buttons && (
                <div style={{ display: 'flex', gap: 6, marginTop: 6 }}>
                  {l.buttons.map((b, j) => (
                    <div key={j} style={{ position: 'relative', flex: 1, borderRadius: 10, padding: '6px 0', textAlign: 'center', fontSize: 16, fontWeight: 600, overflow: 'hidden', background: l.press !== undefined && j === 0 && f >= l.press ? C.lime : won ? 'rgba(255,255,255,0.14)' : C.surface2, color: l.press !== undefined && j === 0 && f >= l.press ? C.limeInk : 'inherit' }}>
                      {b}
                      {l.press !== undefined && j === 0 && <Touch at={l.press} size={50} />}
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      {guardAt !== undefined && f >= guardAt && (
        <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 8, borderRadius: 12, padding: '7px 11px', background: '#eaf6d0', color: C.limeInk, fontSize: 15.5, fontWeight: 560, transform: `translateY(${(1 - settle(f, guardAt, 4)) * 14}px)`, opacity: clamp(settle(f, guardAt, 4) * 2) }}>
          <Icon name="ShieldCheck" size={19} color={C.leaf} />
          Checked before sending: no floor price
        </div>
      )}
      {ledgerAt !== undefined && f >= ledgerAt && (
        <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 8, borderRadius: 12, padding: '7px 11px', background: '#eaf6d0', color: C.limeInk, fontSize: 15.5, fontWeight: 560, transform: `translateY(${(1 - settle(f, ledgerAt, 4)) * 14}px)`, opacity: clamp(settle(f, ledgerAt, 4) * 2) }}>
          <Icon name="BadgeCheck" size={19} color={C.leaf} />
          Cites a real offer from the ledger
        </div>
      )}
      <div style={{ marginTop: 12, display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', borderTop: `1px solid ${won ? 'rgba(255,255,255,0.15)' : C.line}`, paddingTop: 10 }}>
        <span style={{ fontSize: 15.5, color: mute }}>{status}</span>
        <span style={{ fontSize: 22, fontWeight: 600, fontVariantNumeric: 'tabular-nums' }}>{best ? naira(best) : '—'}</span>
      </div>
    </div>
  );
};

/** An English line under a Hausa voice: who speaks, then what they say. Sits low on the ground, no plate. */
export const Caption: React.FC<{ from: number; to: number; who: string; text: string; x?: number; w?: number; y?: number }> = ({ from, to, who, text, x = 960, w = 1300, y = 1000 }) => {
  const f = useCurrentFrame();
  if (f < from - 2 || f > to + 12) return null;
  const p = settle(f, from, 4);
  const q = f > to ? at(f, to, 10, ease.in) : 0;
  return (
    <div
      style={{
        position: 'absolute', left: x - w / 2, width: w, top: y, transform: `translateY(-100%) translateY(${(1 - p) * 16 + q * 10}px)`,
        textAlign: 'center', fontFamily: sans, fontSize: 30, lineHeight: 1.35, color: C.ink, opacity: clamp(p * 2) * (1 - q),
      }}
    >
      <span style={{ color: C.leaf2, fontWeight: 600 }}>{who} </span>
      <span style={{ fontWeight: 430 }}>{text}</span>
    </div>
  );
};
