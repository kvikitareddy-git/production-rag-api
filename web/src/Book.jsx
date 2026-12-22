import React from "react";

export function Book() {
  return (
    <svg className="book" viewBox="0 0 236 128" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="leaf" x1="0" x2="1" y1=".15" y2=".4">
          <stop stopColor="#f2edff" />
          <stop offset=".75" stopColor="#fffefc" />
          <stop offset="1" stopColor="#ece6ff" />
        </linearGradient>
        <linearGradient id="leaf2">
          <stop stopColor="#e2d9fc" />
          <stop offset=".34" stopColor="#fbf9ff" />
          <stop offset="1" stopColor="#f9f6ff" />
        </linearGradient>
      </defs>
      <ellipse cx="117" cy="111" rx="90" ry="8" fill="#e9e4f8" opacity=".62" />
      <g
        stroke="#473781"
        strokeWidth="1.75"
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        <path
          d="M43 44Q81 35 117 59Q146 37 190 46L207 100Q170 94 128 110Q119 119 108 110Q66 96 28 101Z"
          fill="#7351d7"
        />
        <path
          d="M46 42L33 96Q74 91 117 109Q161 91 202 95L189 42Q148 35 117 57Q80 36 46 42Z"
          fill="#d5c8fc"
        />
        <path
          d="M42 45L37 90Q81 85 117 109L119 55Q73 29 42 45Z"
          fill="#f7f3ff"
        />
        <path
          d="M189 37L198 90Q148 84 117 109L116 53Q146 35 189 37Z"
          fill="#f5f0ff"
        />
        <path d="M51 28Q87 24 117 52V108Q85 81 42 84Z" fill="url(#leaf)" />
        <path
          d="M117 52Q141 24 181 27L193 83Q147 81 117 108Z"
          fill="url(#leaf2)"
        />
        <path
          d="M56 34Q88 33 112 53M124 51Q143 33 175 33"
          stroke="#b1a0e4"
          strokeWidth="1.15"
        />
        <path
          d="M61 45Q83 44 106 60M59 54Q84 54 105 69M57 63Q81 63 105 78M56 72Q74 72 89 80M130 59Q151 43 173 44M131 67Q151 53 176 53M132 76Q154 62 178 62M132 84Q149 73 159 73"
          stroke="#ab99dd"
          strokeWidth="1.5"
        />
        <path
          d="M150 32Q155 29 162 28L167 62L159 58L154 65Z"
          fill="#ffc774"
          stroke="#624786"
        />
        <path
          d="M105 12C105 22 101 27 94 28C102 29 105 32 106 42C107 32 110 29 117 28C109 27 106 22 105 12Z"
          fill="#c5b3ff"
          stroke="#7857d2"
        />
        <path
          d="M197 13Q198 23 205 24Q198 26 197 35Q196 26 189 24Q196 23 197 13Z"
          fill="#ffc573"
          stroke="#da9349"
          strokeWidth="1.3"
        />
        <path
          d="M21 55Q22 62 28 63Q22 64 21 71Q20 64 14 63Q20 62 21 55Z"
          fill="#b9a8fb"
          stroke="#7857d2"
          strokeWidth="1.3"
        />
        <path
          d="M28 24L36 30M43 15L46 21M210 56L218 52M210 65L221 66M131 16L136 9"
          stroke="#9d87e2"
          strokeWidth="2"
        />
      </g>
      <circle cx="79" cy="14" r="2.5" fill="#f4af5d" />
      <circle cx="177" cy="10" r="2" fill="#a994e5" />
      <circle cx="22" cy="84" r="2" fill="#d19a5e" />
    </svg>
  );
}
