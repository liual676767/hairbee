<template>
  <svg
    viewBox="0 0 76 66"
    fill="none"
    stroke="currentColor"
    stroke-width="2.2"
    stroke-linecap="round"
    aria-hidden="true"
  >
    <path d="M34 16Q33 7 26 6M42 16Q43 7 50 6" />
    <g fill="#fffaf0" class="wings">
      <path
        d="M32 29C21 -2 -5 23 10 34Q19 41 32 29ZM44 29C55 -2 81 23 66 34Q57 41 44 29Z"
      />
      <path d="M31 30C8 32 17 58 28 43ZM45 30C68 32 59 58 48 43Z" />
    </g>
    <path d="M38 61C21 50 24 23 38 23S55 50 38 61Z" fill="#e4b058" />
    <path d="M28 36Q38 41 48 36M29 47Q38 51 47 47" stroke-width="5" />
    <ellipse cx="38" cy="22" rx="10" ry="9" fill="currentColor" />
    <path d="M35 21v1m6-1v1" stroke="white" />
  </svg>
</template>
<style scoped>
.wings {
  transform-origin: center;
  transition: transform var(--bee-fast);
}
a:hover .wings,
button:hover .wings {
  transform: scaleY(0.74);
}
</style>
