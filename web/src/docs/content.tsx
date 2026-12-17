import { useState } from "react";
import { Link } from "react-router-dom";
import Cld from "../components/Cld";
import { LOOP_META } from "../components/cldLayout";
import { ISSUE_HELP, pretty } from "../components/OfferPanel";
import { LOOPS, type Loop } from "../types";

function Objective() {
  return (
    <>
      <p>
        riparia is a teaching game for the IIASA Raiffa course on negotiation. Two countries that share a river negotiate a treaty,
        live with it for ten years, and come back to the table. They do this three times.
      </p>
      <p>
        Most negotiation exercises end when the deal is signed. Real treaties start there. What a treaty does to trust, to dams and to
        grievance decides what can be agreed next time. The game makes that visible.
      </p>
      <h2>What participants should take away</h2>
      <ul>
        <li><b>Negotiation analysis.</b> Use a BATNA to judge an offer, find trades across issues, and see how far a deal sits from the Pareto frontier.</li>
        <li><b>Systems thinking.</b> Read a causal loop diagram, tell a reinforcing loop from a balancing one, and spot where a delay hides a problem.</li>
        <li><b>The link between them.</b> A treaty is an intervention in a feedback system. The terms you sign decide which loops run.</li>
      </ul>
      <h2>Same river, three treaties</h2>
      <p>
        Here the same package is signed in all three periods, with the same weather. Trust starts at 0.60 in each case. Only the treaty differs.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>Treaty</th><th>Main terms</th><th>Trust after 30 years</th><th>Grievance after 30 years</th><th>Dominant loops</th></tr></thead>
          <tbody>
            <tr><td><b>Upstream's wish list</b></td><td>Large dam, fill any time, low fixed release, no data, no dispute mechanism</td><td>0.14</td><td>4.7</td><td>B2, B2, B2</td></tr>
            <tr><td><b>Strong but rigid</b></td><td>Medium dam, high fixed release, weekly data, arbitration</td><td>0.15</td><td>0.7</td><td>B1, B2, B1</td></tr>
            <tr><td><b>Adaptive</b></td><td>Small dam, rule that follows the river, daily verified data, neutral expert</td><td>0.44</td><td>0.9</td><td>R1, R1, B1</td></tr>
          </tbody>
        </table>
      </div>
      <p>
        The middle row is the one to discuss. Arbitration keeps grievance low, yet trust ends as low as in the first treaty, because a
        fixed rule keeps failing in dry years and every case costs trust. These are outputs of an illustrative model, not evidence about real treaties.
      </p>
      <h2>Who it is for</h2>
      <p>A facilitated class of 60 to 90 minutes, designed for 10 to 60 people, in pairs or alone. Anyone can also <Link to="/">practise alone</Link> without a class.</p>
    </>
  );
}

function Design() {
  return (
    <>
      <p>One idea drives the design: the result of each negotiation becomes the starting point of the next.</p>
      <ol>
        <li><b>Negotiate.</b> The two sides exchange whole packages covering seven issues. Each side sees only its own score.</li>
        <li><b>Run the river.</b> The agreed package, or the no-deal outcome, goes through a water model for ten years, dry years included.</li>
        <li><b>Update the stocks.</b> Trust, upstream storage and downstream grievance change. The climate drifts drier and more variable.</li>
        <li><b>Return to the table.</b> Storage and grievance shift each side's BATNA. Trust changes how the scripted opponent bargains.</li>
      </ol>
      <h2>The seven issues</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Issue</th><th>What it does</th><th>Acts on</th></tr></thead>
          <tbody>
            {Object.entries(ISSUE_HELP).map(([k, h]) => (
              <tr key={k}><td><b>{pretty(k)}</b></td><td>{h.text}</td><td>{h.loop ? <span className={`chip ${h.loop}`}>{h.loop}</span> : "Scores only"}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Choices behind the design</h2>
      <ul>
        <li><b>Everyone gets the same weather and the same scripted opponent.</b> Differences across the room then come from the treaties, so runs can be compared.</li>
        <li><b>The opponent follows a fixed rule.</b> It accepts offers above its BATNA plus a margin that shrinks as trust grows. The debrief explains the rule.</li>
        <li><b>Every loop on screen is tied to the simulation.</b> After each period the app shows which loop did most of the work. One link is closed by the players: pressure to renegotiate becomes the next round of talks.</li>
        <li><b>Scores of the other side stay hidden until the end.</b> The debrief then shows both, with the frontier and the better deals that were missed.</li>
      </ul>
      <h2>What works now, and what comes next</h2>
      <p><b>Working:</b> practice mode, live pairs and solo play, three periods, the live loop diagram, the debrief, the facilitator dashboard, a before-and-after quiz, the generic and Indus scenarios.</p>
      <p>
        <b>Planned:</b> "Map your understanding". Participants answer questions about how the basin works, the app builds their own causal
        loop diagram from the answers, and the debrief sets it beside the model's. A wider{" "}
        <a href={`${import.meta.env.BASE_URL}reference-map.html`} target="_blank" rel="noopener">reference map of the basin</a> is a first draft of that content. It has not been reviewed yet.
      </p>
    </>
  );
}

function HowToPlay() {
  return (
    <>
      <p>You bargain over a river treaty with the country next door. When you agree, ten years pass, and you bargain again with whatever those years left behind. You do this three times.</p>
      <h2>Your first game, click by click</h2>
      <ol>
        <li>On the <Link to="/">home page</Link>, leave "Play downstream" selected and press <b>Practise alone now</b>. The computer plays the upstream country.</li>
        <li>Upstream has already opened with its wish list: a large dam, no data, no dispute mechanism. That offer is worth <b>56</b> to you. Your BATNA is <b>44</b>, so it beats no deal, but you can do better.</li>
        <li>On the right, press <b>Balanced</b>. The seven choices fill in, and your score shows <b>84</b>. Press <b>Send offer</b>.</li>
        <li>Upstream refuses and sends a counter-offer. Keep pressing <b>Send offer</b>. It gives a little ground each time and accepts your fourth offer.</li>
        <li>Ten years pass. Trust has risen from 0.60 to <b>0.68</b>, and the trust loop (R1) drove the period. Press <b>Go to period 2</b>.</li>
        <li>Play periods 2 and 3 the same way, or try something else. Your debrief opens at the end.</li>
      </ol>
      <p><b>Then play it again and simply accept upstream's first offer each time.</b> Compare the two debriefs. The difference between them is the point of the game.</p>
      <h2>Two ways to play</h2>
      <ul>
        <li><b>Alone:</b> on the <Link to="/">home page</Link>, pick a basin and a side and press "Practise alone now". No room or code needed.</li>
        <li><b>In class:</b> scan the QR code or type the room code, choose a nickname, and pick pair or solo. Controls unlock when the facilitator opens the period.</li>
      </ul>
      <h2>One period, step by step</h2>
      <ol>
        <li>Read the blue "Now" line at the top. It always says what to do next.</li>
        <li>Pick a level for each of the seven issues, or load an example and adjust it. Your score updates as you change them.</li>
        <li>Compare your score with your BATNA. Below it, you are better off with no deal.</li>
        <li>Send the offer. The other side accepts or counters. Upstream always opens.</li>
        <li>You have six offers each per period. If both sides run out, talks fail and the no-deal outcome applies.</li>
        <li>Ten years pass. Read which loop drove them, then start the next period.</li>
      </ol>
      <h2>Reading the score bar</h2>
      <p>The bar under your offer runs from 0 to 100. The black line is what the selected package is worth to you. The colour changes at your BATNA.</p>
      <ul>
        <li><b>Red:</b> below your BATNA. Refuse it. In the current version only upstream can land here: every possible deal beats downstream's BATNA (see <Link to="/docs/limits">Limits</Link>).</li>
        <li><b>Green:</b> above your BATNA. Worth considering, but it may not be the best you can get, and the other side may not accept it.</li>
      </ul>
      <p>Treat your BATNA as a minimum, not a target. Don't compare your score with the other side's: each one measures a deal against that country's own priorities.</p>
      <h2>Tips</h2>
      <ul>
        <li>Don't split every issue down the middle. Give way on what you value less and ask for what you value more.</li>
        <li>Watch the stocks on the left as well as your score. Falling trust makes the next deal harder.</li>
        <li>In the Indus scenario you can load the opening positions from the Baglihar and Kishenganga disputes. They are simplified analogies.</li>
      </ul>
      <h2>Words you will meet</h2>
      <div className="scroll">
        <table><tbody>
          <tr><td><b>BATNA</b></td><td>Best alternative to a negotiated agreement: what you get if talks fail.</td></tr>
          <tr><td><b>ZOPA</b></td><td>Zone of possible agreement: every deal that beats both sides' BATNAs.</td></tr>
          <tr><td><b>Pareto frontier</b></td><td>Deals where neither side can gain without the other losing.</td></tr>
          <tr><td><b>Post-settlement settlement</b></td><td>A deal found after signing that is better for both sides. The debrief lists what you missed.</td></tr>
          <tr><td><b>Stock</b></td><td>Something that builds up or drains over time, such as trust or grievance.</td></tr>
        </tbody></table>
      </div>
    </>
  );
}

function System() {
  const [sel, setSel] = useState<Loop>("R1");
  return (
    <>
      <p>Four loops connect one treaty to the next. Click a loop to follow it. "+" means the two things move together, "−" means they move in opposite directions.</p>
      <div className="card"><Cld selected={sel} onSelect={setSel} /></div>
      <h2>Reinforcing and balancing</h2>
      <p>A reinforcing loop (R) amplifies change, for better or worse. A balancing loop (B) pushes back against it.</p>
      {LOOPS.map((l) => <p key={l}><b style={{ color: LOOP_META[l].color }}>{LOOP_META[l].name}.</b> {LOOP_META[l].text} {LOOP_META[l].lever}</p>)}
      <h2>What carries over</h2>
      <ul>
        <li><b>Trust</b> (0 to 1) rises when downstream sees promises kept and falls faster when it sees shortfalls. Less data sharing means a longer delay: from one year with daily data to three years with none.</li>
        <li><b>Upstream storage</b> grows toward the treaty's cap. A dam takes four years to finish.</li>
        <li><b>Downstream grievance</b> builds from shortfalls and fades slowly. Past a threshold it becomes a dispute.</li>
        <li><b>Climate drift</b> is outside anyone's control. Average flow falls by 5% in period 2 and 10% in period 3, with wider swings.</li>
      </ul>
      <h2 id="score">How an offer is scored</h2>
      <p>
        Each side scores an offer out of 100, using its own priorities. Every item gets 0 to 100 points, is multiplied by its weight, and the
        results are added up. Here is the "Balanced" offer for downstream in period 1:
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>Part of the score</th><th>What it covers</th><th>Points</th></tr></thead>
          <tbody>
            <tr><td><b>Treaty terms</b></td><td>The seven issues. For example, weekly data is worth 80 × 0.06 = 4.8.</td><td>31.3</td></tr>
            <tr><td><b>River results</b></td><td>Water, crops and jobs from the water model. For example, farm income is worth 100 × 0.18 = 18.</td><td>53.0</td></tr>
            <tr><td><b>Total</b></td><td></td><td><b>84.3</b></td></tr>
          </tbody>
        </table>
      </div>
      <p>The score says how good a deal is. The BATNA says how good it has to be. They are calculated in different ways.</p>
      <h2 id="batna">How the BATNA is calculated</h2>
      <p>Each side's BATNA is a set starting value, adjusted at the start of every period:</p>
      <ul>
        <li><b>Upstream</b> = 45 + 10 × storage built</li>
        <li><b>Downstream</b> = 45 − 8 × storage built + 3 × grievance (grievance counts up to 3)</li>
      </ul>
      <p>Storage runs from 0 (none) to 1 (the largest dam). A built dam gives upstream control over timing with or without a deal. Grievance makes a weak deal harder for downstream to accept.</p>
      <div className="scroll">
        <table>
          <thead><tr><th></th><th>Storage</th><th>Grievance</th><th>Upstream BATNA</th><th>Downstream BATNA</th></tr></thead>
          <tbody>
            <tr><td><b>Start</b></td><td>0.20</td><td>0.20</td><td>47.0</td><td>44.0</td></tr>
            <tr><td><b>After ten years with no deal</b></td><td>0.91</td><td>1.90</td><td>54.1</td><td>43.4</td></tr>
          </tbody>
        </table>
      </div>
      <p>The values 45, 10, 8 and 3 are teaching assumptions, not estimates from data. See <Link to="/docs/limits">Limits</Link> for what this leaves out.</p>
      <p>The full equations and references are in the <a href="https://github.com/awais307/riparia/blob/main/docs/METHODOLOGY.md" target="_blank" rel="noopener">methodology document</a>.</p>
    </>
  );
}

function Facilitate() {
  return (
    <>
      <p>You need one screen for the room and one device per participant. Plan for about 75 minutes.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Minutes</th><th>What happens</th><th>What you do</th></tr></thead>
          <tbody>
            <tr><td>0–10</td><td>Join, consent, short quiz</td><td>On the home page choose "Class rooms", create a room and show the QR code.</td></tr>
            <tr><td>10–15</td><td>Introduce the loops</td><td>Show <Link to="/docs/system">the system page</Link>. Ask which loop they expect to dominate.</td></tr>
            <tr><td>15–50</td><td>Three periods, about 12 minutes each</td><td>Press "Open period". Use "Force advance" for anyone still negotiating: their talks end without a deal.</td></tr>
            <tr><td>50–75</td><td>Quiz, then debrief</td><td>Press "Unlock debrief". Compare trust paths and settlements on your dashboard.</td></tr>
          </tbody>
        </table>
      </div>
      <h2>Questions for the debrief</h2>
      <ul>
        <li>Two runs signed similar first treaties. Why did their trust diverge?</li>
        <li>Who signed a deal that scored well and regretted it later? Which loop was it?</li>
        <li>Who had arbitration and still lost trust? What was it unable to fix?</li>
        <li>Which deals were better for both sides, and what stopped people finding them?</li>
      </ul>
      <h2>If something goes wrong</h2>
      <ul>
        <li><b>A partner leaves:</b> press "Partner gone → solo" on the roster. The other player continues against the scripted opponent.</li>
        <li><b>Someone is left without a partner:</b> use "Pair with…" on the roster.</li>
        <li><b>A phone loses connection:</b> reopening the page on the same device resumes the game.</li>
        <li><b>You close the dashboard:</b> keep its full link. It holds your facilitator key, so don't share it.</li>
      </ul>
      <h2>Data</h2>
      <p>Only a nickname is asked for. Participants choose whether their data may be used for research, and can play either way. The CSV export leaves out those who said no.</p>
    </>
  );
}

function Limits() {
  return (
    <>
      <p>riparia is a teaching instrument. It is not a calibrated model of any basin, and its results should not be quoted as evidence about a real treaty.</p>
      <ul>
        <li><b>The numbers are illustrative.</b> Trust, grievance, construction and BATNA shifts use values chosen so that each loop can dominate under plausible play.</li>
        <li><b>Trust is one number shared by both sides.</b> Real trust differs between countries, agencies and audiences.</li>
        <li><b>The zone of possible agreement starts very wide.</b> In period 1 about nine in ten packages beat both BATNAs, and the zone narrows only slightly later. What shifts between periods is each side's BATNA and the scripted opponent's stance.</li>
        <li>
          <b>The BATNA is assumed, and it does not match the simulated no-deal outcome.</b> Scored like an offer in period 1, the no-deal package is
          worth 93.5 to upstream and 59.2 to downstream, well above their BATNAs of 47 and 44. Read the BATNA as a stylised reservation value. The
          gap could stand for costs of failure that the scoring leaves out, such as political and legal costs, but the model does not calculate them.
          Deriving the BATNA from the simulated outcome is the next modelling step.
        </li>
        <li>
          <b>Downstream's BATNA never rules out a deal.</b> Its worst possible package scores 56.4 in period 1, and its BATNA can never rise
          above 54. Downstream still has to bargain for a better deal, but its BATNA does not yet do the job it should.
        </li>
        <li><b>Compliance means water delivered.</b> Nobody in the model cheats on purpose.</li>
        <li><b>"Dominant loop" is a simple attribution:</b> the loop that caused the largest scaled change in the stocks. It is not a formal loop-dominance analysis.</li>
        <li><b>The Indus scenario borrows the setting, not the hydrology.</b> It uses the same synthetic river as the generic basin.</li>
      </ul>
      <p>The full list is in <a href="https://github.com/awais307/riparia/blob/main/LIMITATIONS.md" target="_blank" rel="noopener">LIMITATIONS.md</a>.</p>
    </>
  );
}

export const SECTIONS = [
  { slug: "objective", title: "Objective", heading: "Objective", Body: Objective },
  { slug: "design", title: "Design", heading: "How the game is designed", Body: Design },
  { slug: "play", title: "How to play", heading: "How to play", Body: HowToPlay },
  { slug: "system", title: "The system", heading: "The river as a feedback system", Body: System },
  { slug: "facilitate", title: "Run a session", heading: "Run a session", Body: Facilitate },
  { slug: "limits", title: "Limits", heading: "What the model does not claim", Body: Limits },
];
