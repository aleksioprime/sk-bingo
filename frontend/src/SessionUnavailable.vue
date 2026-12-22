<script setup lang="ts">
defineProps<{ screen: boolean; removed: boolean }>();
</script>
<template>
  <section class="unavailable" role="alert">
    <div>
      <div class="over">{{ screen ? "Экран ведущего" : "СК Бинго" }}</div>
      <h1>{{ removed ? "Сессия удалена" : "Сессия недоступна" }}</h1>
      <p v-if="screen">
        <template v-if="!removed"
          >Возможно, сессию удалили или у вас нет доступа к ней.
        </template>
        Откройте каталог и выберите нужное бинго. Прошлые запуски можно найти в
        истории сессий.
      </p>
      <p v-else>
        Попросите у ведущего актуальный QR-код или шестизначный код для входа.
      </p>
      <a :href="screen ? '/' : '/join'"
        >{{ screen ? "Перейти к моим бинго" : "Присоединиться по коду" }}
        <span aria-hidden="true">→</span></a
      >
    </div>
    <svg aria-hidden="true" viewBox="0 0 300 246" fill="none">
      <g transform="rotate(-10 150 122)">
        <rect x="41" y="23" width="190" height="196" rx="26" fill="#6122c4" />
        <g fill="#8752db">
          <rect
            v-for="i in 9"
            :key="i"
            :x="58 + ((i - 1) % 3) * 54"
            :y="41 + Math.floor((i - 1) / 3) * 55"
            width="47"
            height="47"
            rx="10"
          />
        </g>
        <rect x="58" y="41" width="47" height="47" rx="10" fill="#e2fb60" />
        <path
          d="M70 64l8 8 15-17"
          stroke="#371168"
          stroke-width="6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <g
          fill="white"
          text-anchor="middle"
          font-family="Arial"
          font-size="21"
          font-weight="700"
        >
          <text x="135" y="72">12</text>
          <text x="189" y="72">03</text>
          <text x="81" y="127">08</text>
          <text x="81" y="182">21</text>
        </g>
      </g>
      <path
        d="M231 183l41 40"
        stroke="#371168"
        stroke-width="22"
        stroke-linecap="round"
      />
      <circle
        cx="191"
        cy="148"
        r="58"
        fill="#e2fb60"
        stroke="#371168"
        stroke-width="10"
      />
      <text
        x="191"
        y="174"
        text-anchor="middle"
        font-family="Arial"
        font-weight="700"
        font-size="76"
        fill="#371168"
      >
        ?
      </text>
    </svg>
  </section>
</template>
<style scoped>
.unavailable {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  max-width: 1000px;
  width: 100%;
  margin: auto;
  padding: clamp(28px, 4.5vw, 62px);
  background: #f3edff;
  border-radius: 28px;
}
h1 {
  color: #281741;
  font-size: clamp(34px, 4vw, 54px);
  margin: 12px 0 18px;
  text-wrap: balance;
}
p {
  max-width: 510px;
  font-size: clamp(16px, 1.5vw, 19px);
  line-height: 1.48;
}
a {
  display: inline-flex;
  align-items: center;
  gap: 16px;
  background: var(--p);
  color: white;
  padding: 14px 20px;
  font-weight: bold;
  text-decoration: none;
  border-radius: 14px;
  margin-top: 16px;
}
a:hover {
  background: #491596;
}
svg {
  width: 31%;
  flex: none;
}
@media (max-width: 700px) {
  .unavailable {
    flex-direction: column-reverse;
    align-items: center;
    text-align: center;
    gap: 12px;
    padding: 24px 16px;
  }
  svg {
    width: 128px;
  }
  h1 {
    font-size: 32px;
  }
  a {
    padding: 14px 16px;
    gap: 8px;
  }
}
</style>
