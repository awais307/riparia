import type { RoomInfo, Snapshot } from "../types";
export default function Debrief({ snap }: { snap: Snapshot; room: RoomInfo; nickname: string }) {
  return <div className="card">Debrief (Task 11) · {snap.periods.length} periods</div>;
}
