import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { TopBar } from "../App";
import { api } from "../api";
import Quiz from "../components/Quiz";
import { loadSession, saveSession } from "../session";
import type { RoomInfo } from "../types";
import { useRoom } from "../useRoom";
import Debrief from "./Debrief";
import Period from "./Period";

export default function Play() {
  const { code = "" } = useParams();
  const [session, setSession] = useState(() => loadSession(code));
  const [room, setRoom] = useState<RoomInfo | null>(null);
  const live = useRoom(code, session?.pid ?? null);

  useEffect(() => {
    api.room(code).then(setRoom).catch(() => setRoom(null));
  }, [code]);

  if (!session) {
    return (
      <>
        <TopBar />
        <main><div className="narrow card">You have not joined this room on this device. <Link to={`/?room=${code}`}>Join {code}</Link></div></main>
      </>
    );
  }
  const snap = live.snapshot;
  const right = (
    <>
      <span>{session.nickname}{snap ? ` · ${room?.party_names[snap.side] ?? snap.side}` : ""}</span>
      <span className={`dot ${live.connected ? "on" : ""}`} title={live.connected ? "connected" : "reconnecting"} />
      <span>{session.practice ? "practice" : code}</span>
    </>
  );
  if (!snap || !room) {
    return (<><TopBar right={right} /><main><div className="narrow card">Connecting…</div></main></>);
  }

  const finished = snap.status === "finished";
  if (finished && snap.room.debrief_unlocked && !session.postQuiz) {
    const done = async (answers: number[]) => {
      await api.quiz(code, session.pid, "post", answers).catch(() => {});
      const s = { ...session, postQuiz: true };
      saveSession(code, s);
      setSession(s);
    };
    return (<><TopBar right={right} /><main><div className="narrow card"><Quiz items={room.quiz} phase="post" onDone={done} /></div></main></>);
  }
  return (
    <>
      <TopBar right={right} />
      <main>
        {live.error && (
          <div className="banner err spread">
            <span>{live.error.message}</span>
            <button className="btn ghost" onClick={live.clearError}>OK</button>
          </div>
        )}
        {finished && snap.room.debrief_unlocked ? (
          <Debrief snap={snap} room={room} nickname={session.nickname} practice={!!session.practice} />
        ) : (
          <Period snap={snap} room={room} send={live.send} preview={live.preview} practice={!!session.practice} />
        )}
      </main>
    </>
  );
}
