import { useState } from "react";
import type { QuizItem } from "../types";

export default function Quiz({ items, phase, onDone }: { items: QuizItem[]; phase: "pre" | "post"; onDone: (answers: number[]) => void }) {
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState<number[]>(Array(items.length).fill(-1));
  const item = items[i];
  const pick = (k: number) => setAnswers((a) => a.map((v, j) => (j === i ? k : v)));
  return (
    <div>
      <h3>{phase === "pre" ? "Before you start" : "Before your debrief"} · {i + 1} of {items.length}</h3>
      <p style={{ margin: "0 0 8px", fontSize: 15 }}>{item.prompt}</p>
      {item.options.map((o, k) => (
        <label key={k} className={`opt ${answers[i] === k ? "on" : ""}`}>
          <input type="radio" name={item.id} checked={answers[i] === k} onChange={() => pick(k)} style={{ marginRight: 8 }} />
          {o}
        </label>
      ))}
      <div className="spread" style={{ marginTop: 14 }}>
        <button className="btn ghost" disabled={i === 0} onClick={() => setI(i - 1)}>← Back</button>
        {i < items.length - 1 ? (
          <button className="btn" disabled={answers[i] < 0} onClick={() => setI(i + 1)}>Next →</button>
        ) : (
          <button className="btn" disabled={answers.some((a) => a < 0)} onClick={() => onDone(answers)}>Finish</button>
        )}
      </div>
    </div>
  );
}
