import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { TopBar } from "../App";
import { api } from "../api";
import Consent from "../components/Consent";
import Quiz from "../components/Quiz";
import { facilitatorKey, loadSession, saveSession } from "../session";
import type { RoomInfo, Side } from "../types";

type Mode = "pairA" | "pairB" | "solo";

export default function Join() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  const [code, setCode] = useState((params.get("room") || "").toUpperCase());
  const [nickname, setNickname] = useState("");
  const [mode, setMode] = useState<Mode>("solo");
  const [soloSide, setSoloSide] = useState<Side>("B");
  const [room, setRoom] = useState<RoomInfo | null>(null);
  const [step, setStep] = useState<"details" | "consent" | "quiz">("details");
  const [pid, setPid] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // facilitator create form
  const [scenarios, setScenarios] = useState<{ key: string; name: string }[]>([]);
  const [scenario, setScenario] = useState("generic");
  const [consentText, setConsentText] = useState("");

  useEffect(() => {
    api.scenarios().then(setScenarios).catch(() => {});
  }, []);

  useEffect(() => {
    const c = code.trim();
    if (/^RIP-\d{4}$/.test(c)) {
      api.room(c).then((r) => {
        setRoom(r);
        const s = loadSession(c);
        if (s?.pid && s.preQuiz) nav(`/r/${c}/play`);
      }).catch(() => setRoom(null));
    } else setRoom(null);
  }, [code, nav]);

  const names = room?.party_names || { A: "Country A", B: "Country B" };

  async function join(consent: boolean) {
    if (!room) return;
    setError(null);
    try {
      const body =
        mode === "solo"
          ? { nickname, role: "solo" as const, side: soloSide, consent }
          : { nickname, role: "pair" as const, side: (mode === "pairA" ? "A" : "B") as Side, consent };
      const r = await api.join(room.code, body);
      saveSession(room.code, { pid: r.participant_id, nickname });
      setPid(r.participant_id);
      setStep("quiz");
    } catch (e) {
      setError((e as Error).message);
      setStep("details");
    }
  }

  async function finishQuiz(answers: number[]) {
    if (!room || !pid) return;
    await api.quiz(room.code, pid, "pre", answers).catch(() => {});
    saveSession(room.code, { pid, nickname, preQuiz: true });
    nav(`/r/${room.code}/play`);
  }

  async function createRoom() {
    try {
      const r = await api.createRoom(scenario, consentText.trim() || undefined);
      localStorage.setItem(facilitatorKey(r.code), r.facilitator_token);
      nav(`/r/${r.code}/facilitator?token=${encodeURIComponent(r.facilitator_token)}`);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <>
      <TopBar />
      <main>
        <div className="narrow card">
          {error && <div className="banner err">{error}</div>}
          {step === "details" && (
            <>
              <h2>Join a negotiation room</h2>
              <div className="sub">{room ? `${room.scenario_name}` : "Enter the room code your facilitator shows."}</div>
              <div className="row" style={{ marginTop: 14 }}>
                <input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="RIP-0000"
                  style={{ width: 150, fontWeight: 700, letterSpacing: 1 }} />
                <input value={nickname} onChange={(e) => setNickname(e.target.value)} maxLength={24}
                  placeholder="Nickname (no real name needed)" style={{ flex: 1 }} />
              </div>
              <div className="modes">
                <button className={`mode ${mode === "pairA" ? "on" : ""}`} onClick={() => setMode("pairA")}>
                  <b>Pair · {names.A}</b><span className="sub">Upstream. Play live against a partner on another device.</span>
                </button>
                <button className={`mode ${mode === "pairB" ? "on" : ""}`} onClick={() => setMode("pairB")}>
                  <b>Pair · {names.B}</b><span className="sub">Downstream. Play live against a partner.</span>
                </button>
                <button className={`mode ${mode === "solo" ? "on" : ""}`} onClick={() => setMode("solo")}>
                  <b>Solo</b><span className="sub">Play against a scripted counterpart. Everyone faces the same opponent.</span>
                </button>
              </div>
              {mode === "solo" && (
                <div className="row" style={{ marginBottom: 10 }}>
                  <span className="sub">Play as</span>
                  <select value={soloSide} onChange={(e) => setSoloSide(e.target.value as Side)}>
                    <option value="A">{names.A} (upstream)</option>
                    <option value="B">{names.B} (downstream)</option>
                  </select>
                </div>
              )}
              <div className="spread">
                <span className="sub">{room ? "Room found." : ""}</span>
                <button className="btn" disabled={!room || !nickname.trim()} onClick={() => setStep("consent")}>Continue →</button>
              </div>
            </>
          )}
          {step === "consent" && room && <Consent text={room.consent_text} onChoose={join} />}
          {step === "quiz" && room && <Quiz items={room.quiz} phase="pre" onDone={finishQuiz} />}
        </div>

        {step === "details" && (
          <div className="narrow card" style={{ marginTop: 0 }}>
            <h3>Facilitator · create a room</h3>
            <div className="row">
              <select value={scenario} onChange={(e) => setScenario(e.target.value)}>
                {scenarios.map((s) => <option key={s.key} value={s.key}>{s.name}</option>)}
              </select>
              <button className="btn ghost" onClick={createRoom}>Create room</button>
            </div>
            <textarea value={consentText} onChange={(e) => setConsentText(e.target.value)} rows={2}
              placeholder="Optional: your institution's consent wording (leave blank for the default)"
              style={{ width: "100%", marginTop: 8 }} />
          </div>
        )}
      </main>
    </>
  );
}
