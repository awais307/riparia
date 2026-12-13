export default function Consent({ text, onChoose }: { text: string; onChoose: (consent: boolean) => void }) {
  return (
    <div>
      <h3>Before you play</h3>
      <p style={{ fontSize: 15 }}>{text}</p>
      <p className="sub">Either choice lets you play. Only your nickname is stored with your choices.</p>
      <div className="row" style={{ marginTop: 14 }}>
        <button className="btn" onClick={() => onChoose(true)}>Yes, my data may be used</button>
        <button className="btn ghost" onClick={() => onChoose(false)}>No, don't use my data</button>
      </div>
    </div>
  );
}
