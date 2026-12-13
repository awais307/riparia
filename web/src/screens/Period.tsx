import type { RoomInfo, Snapshot } from "../types";
export default function Period({ snap }: { snap: Snapshot; room: RoomInfo; send: (m: object) => void; preview: number | null }) {
  return <div className="card">Period {snap.period} (screen built in Task 10)</div>;
}
