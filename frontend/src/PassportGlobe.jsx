export function PassportArrival() {
  return <svg className="passport-arrival" viewBox="0 0 640 400" aria-hidden="true" focusable="false">
    <defs>
      <filter id="arrival-paper-shadow" x="-20%" y="-20%" width="145%" height="155%">
        <feDropShadow dx="0" dy="9" stdDeviation="8" floodColor="#071b1d" floodOpacity=".28" />
      </filter>
      <linearGradient id="arrival-back-paper" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#fff8e9" /><stop offset="1" stopColor="#e5d8bc" />
      </linearGradient>
      <linearGradient id="arrival-note-paper" x1="0" y1="0" x2="0.9" y2="1">
        <stop offset="0" stopColor="#fffdf4" /><stop offset="1" stopColor="#f0ead9" />
      </linearGradient>
    </defs>

    <path className="arrival-desk" d="M26 46Q26 28 46 28h548q18 0 18 20v304q0 19-19 19H45q-19 0-19-19z" />
    <path className="arrival-desk-rule" d="M47 341h546" />
    <path className="arrival-binding" d="M306 73v253" />
    <circle className="arrival-binding-hole" cx="306" cy="124" r="4" />
    <circle className="arrival-binding-hole" cx="306" cy="201" r="4" />
    <circle className="arrival-binding-hole" cx="306" cy="278" r="4" />

    <g className="arrival-paper-stack">
      <g className="arrival-paper arrival-application" transform="rotate(-7 181 208)" filter="url(#arrival-paper-shadow)">
        <rect className="arrival-sheet" x="64" y="67" width="218" height="286" rx="9" />
        <path className="arrival-sheet-topline" d="M82 104h182" />
        <circle className="arrival-mark" cx="91" cy="91" r="7" />
        <text className="arrival-doc-label" x="107" y="95">APPLICATION</text>
        <text className="arrival-field-label" x="84" y="132">DETAILS TO CHECK</text>
        <path className="arrival-document-line" d="M84 149h168M84 162h134M84 191h167M84 204h118M84 233h166M84 246h142" />
        <rect className="arrival-field-highlight" x="80" y="177" width="175" height="22" rx="4" />
        <path className="arrival-highlight-rule" d="M89 188h103" />
        <path className="arrival-document-line faint" d="M84 277h163M84 290h139M84 319h113" />
        <path className="arrival-margin-notch" d="M264 76v268" />
      </g>

      <g className="arrival-paper arrival-receipt" transform="rotate(5 276 229)" filter="url(#arrival-paper-shadow)">
        <path className="arrival-receipt-edge" d="M204 129h162v196l-10-6-10 6-10-6-10 6-10-6-10 6-10-6-10 6-10-6-10 6-10-6-10 6-10-6-10 6z" />
        <circle className="arrival-mark arrival-mark-small" cx="224" cy="152" r="5" />
        <text className="arrival-doc-label" x="237" y="156">RECEIPT</text>
        <path className="arrival-document-line" d="M222 176h127M222 189h89M222 213h127M222 226h73M222 250h127M222 263h96M222 287h126" />
        <rect className="arrival-field-highlight" x="218" y="201" width="132" height="22" rx="4" />
        <path className="arrival-highlight-rule" d="M228 212h75" />
        <path className="arrival-receipt-stamp" d="m326 296 7 7 14-16" />
      </g>
    </g>

    <path className="arrival-paper-to-chat" d="M337 184c19-8 20-25 31-35 9-9 21-12 38-12" />
    <circle className="arrival-connector-dot" cx="337" cy="184" r="4" />
    <circle className="arrival-connector-dot end" cx="404" cy="137" r="4" />

    <g className="arrival-conversation-note" filter="url(#arrival-paper-shadow)">
      <path className="arrival-note-tail" d="M377 78h219q12 0 12 12v158q0 12-12 12h-116l-33 25v-25h-70q-12 0-12-12V90q0-12 12-12z" />
      <text className="arrival-note-kicker" x="404" y="112">A QUESTION TO START WITH</text>
      <path className="arrival-note-rule" d="M404 128h165" />
      <text className="arrival-note-text" x="404" y="161">Ask about a mismatch</text>
      <path className="arrival-note-answer-line" d="M404 179h146M404 191h119" />
      <g className="arrival-source-tag">
        <rect x="402" y="210" width="151" height="28" rx="14" />
        <path className="arrival-link-mark" d="M417 224h7m-4-3 3 3-3 3m8-6h6m-4-3 3 3-3 3" />
        <text x="440" y="228">OFFICIAL SOURCES</text>
      </g>
    </g>
  </svg>;
}

// Compatibility export for any local import that still uses the former component name.
export const PassportGlobe = PassportArrival;
