import { ref, watch, type Ref } from "vue";
import { api, request, HttpError, type Stats, type Content } from "./common";

export function useLive(data: Ref<Content | undefined>) {
  const stats = ref<Stats>();
  const status = ref("Подключаемся…");
  const removed = ref(false);
  watch(data, (content, _, cleanup) => {
    if (!content) return;
    const run = content;
    let source: EventSource | undefined;
    let last = 0,
      polling = false,
      disposed = false;
    function receive(update: Stats) {
      if (update.revision !== run.revision) return location.reload();
      stats.value = update;
      run.state = update.state;
    }
    function stop() {
      source?.close();
      source = undefined;
      last = 0;
    }
    function deleted() {
      stop();
      removed.value = true;
      stats.value = undefined;
      status.value = "Сессия удалена";
    }
    async function fallback() {
      if (polling || !navigator.onLine || removed.value || disposed) return;
      polling = true;
      try {
        const update = await request<Stats>(api + "/stats");
        if (!disposed && !removed.value && !last && navigator.onLine) {
          receive(update);
          status.value = "Обновление каждые 5 секунд";
        }
      } catch (e) {
        if (disposed || last) return;
        if (e instanceof HttpError && e.status === 404) deleted();
        else status.value = "Нет связи · повторяем";
      } finally {
        polling = false;
      }
    }
    function offline() {
      stop();
      status.value = "Нет сети · ждём подключения";
    }
    function connect() {
      if (removed.value || disposed) return;
      stop();
      if (!navigator.onLine) return offline();
      if (!window.EventSource) return void fallback();
      status.value = "Подключаемся…";
      const stream = new EventSource(api + "/stream");
      source = stream;
      streamStarted = Date.now();
      function ping() {
        if (source !== stream) return;
        last = Date.now();
        status.value = "На связи";
      }
      stream.addEventListener("ping", ping);
      stream.addEventListener("removed", () => {
        if (source === stream) deleted();
      });
      stream.onmessage = (e) => {
        if (source !== stream) return;
        receive(JSON.parse(e.data));
        ping();
      };
      stream.onerror = () => {
        if (source !== stream) return;
        last = 0;
        status.value = "Восстанавливаем связь…";
        void fallback();
      };
    }
    let streamStarted = 0;
    function check() {
      if (!navigator.onLine || removed.value) return;
      // A proxy can leave a connection open without delivering any frames.
      if (window.EventSource && Date.now() - (last || streamStarted) > 25000)
        connect();
      if (!last) void fallback();
    }
    function resume() {
      if (document.visibilityState === "visible") check();
    }
    window.addEventListener("online", connect);
    window.addEventListener("offline", offline);
    document.addEventListener("visibilitychange", resume);
    connect();
    const timer = setInterval(check, 5000);
    cleanup(() => {
      disposed = true;
      stop();
      clearInterval(timer);
      document.removeEventListener("visibilitychange", resume);
      window.removeEventListener("online", connect);
      window.removeEventListener("offline", offline);
    });
  });
  return { stats, status, removed };
}
