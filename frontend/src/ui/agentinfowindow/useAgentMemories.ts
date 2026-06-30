import {
  useEffect,
  useRef,
  useState,
  Dispatch,
  SetStateAction,
  useMemo,
} from "react";

interface UseAgentMemoriesOptions {
  agentId: number;
  apiBase: string;
  active: boolean; // 是否為目前分頁
  fullProfile: any;
  setFullProfile: Dispatch<SetStateAction<any>>;
}

export function useAgentMemories({
  agentId,
  apiBase,
  active,
  fullProfile,
  setFullProfile,
}: UseAgentMemoriesOptions) {
  const [memoryQuery, setMemoryQuery] = useState("");
  const [memoryViewMode, setMemoryViewMode] = useState<
    "all" | "short" | "long"
  >("all");
  const [memoryPage, setMemoryPage] = useState(1);
  const [pageSize, setPageSize] = useState<number | "all">(10);
  const [sortMode, setSortMode] = useState<
    "timestamp" | "importance" | "happiness"
  >("timestamp");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [remoteTotal, setRemoteTotal] = useState(0);
  const [remoteItems, setRemoteItems] = useState<any[]>([]);
  const [remoteLoading, setRemoteLoading] = useState(false);
  const [importanceMax, setImportanceMax] = useState(0);
  const [etagDebug, setEtagDebug] = useState<any | null>(null);
  const [showDebug, setShowDebug] = useState(false);
  const [distinctInvolved, setDistinctInvolved] = useState<string[]>([]);
  const [involvedFilter, setInvolvedFilter] = useState("");
  const memCacheRef = useRef<Map<string, { etag?: string; data: any }>>(
    new Map(),
  );

  // 若尚未有 memory_stream 資料，主動補抓一次
  useEffect(() => {
    if (!active) return;
    const ms: any = fullProfile?.memory_stream;
    const shortLen = Array.isArray(ms?.short_term_memory)
      ? ms.short_term_memory.length
      : 0;
    const longLen = Array.isArray(ms?.long_term_memory)
      ? ms.long_term_memory.length
      : 0;
    if (shortLen + longLen === 0) {
      (async () => {
        try {
          const r = await fetch(`${apiBase}/agent/${agentId}/memory_stream`);
          if (!r.ok) {
            const rf = await fetch(`${apiBase}/agent/${agentId}`);
            if (rf.ok) {
              const js = await rf.json();
              const data = js?.data;
              if (data?.memory_stream) {
                setFullProfile((prev: any) => ({
                  ...(prev || {}),
                  memory_stream: data.memory_stream,
                }));
              }
            }
          } else {
            const js = await r.json();
            const val = js?.data?.value;
            if (val)
              setFullProfile((prev: any) => ({
                ...(prev || {}),
                memory_stream: val,
              }));
          }
        } catch {}
      })();
    }
  }, [active, agentId]);

  // 條件變更重置頁碼
  useEffect(() => {
    setMemoryPage(1);
  }, [
    memoryQuery,
    memoryViewMode,
    sortMode,
    sortOrder,
    pageSize,
    involvedFilter,
  ]);

  // 後端抓取 (分頁 / 排序 / 篩選)
  useEffect(() => {
    if (!active) return;
    setRemoteLoading(true);
    const params = new URLSearchParams();
    params.set("type", memoryViewMode);
    params.set("sort", sortMode);
    params.set("order", sortOrder);
    if (memoryQuery.trim()) params.set("q", memoryQuery.trim());
    if (involvedFilter) params.set("involved", involvedFilter.toLowerCase());
    params.set(
      "fields",
      "timestamp,details,importance,happiness,involved_agents",
    );
    if (pageSize !== "all") {
      params.set("limit", String(pageSize));
      params.set("offset", String((memoryPage - 1) * (pageSize as number)));
    } else {
      params.set("limit", "all");
      params.set("offset", "0");
    }
    const url = `${apiBase}/agent/${agentId}/memories?${params.toString()}`;
    const cacheKey = url;
    const existing = memCacheRef.current.get(cacheKey);
    const headers: Record<string, string> = {};
    if (existing?.etag) headers["If-None-Match"] = existing.etag;
    fetch(url, { headers })
      .then(async (r) => {
        if (r.status === 304 && existing) {
          const data = existing.data;
          setRemoteTotal(data.total || 0);
          setRemoteItems(Array.isArray(data.items) ? data.items : []);
          setImportanceMax(data.page_importance_max || 0);
          if (Array.isArray(data.distinct_involved_agents)) {
            const uniq = Array.from(
              new Set<string>(data.distinct_involved_agents.filter(Boolean)),
            );
            uniq.sort((a, b) => a.localeCompare(b));
            setDistinctInvolved(uniq);
          } else setDistinctInvolved([]);
          if (data.etag_signature_components)
            setEtagDebug(data.etag_signature_components);
          return;
        }
        if (!r.ok) return;
        const etag = r.headers.get("ETag") || undefined;
        const js = await r.json();
        if (!js?.data) return;
        memCacheRef.current.set(cacheKey, { etag, data: js.data });
        while (memCacheRef.current.size > 60) {
          const first = memCacheRef.current.keys().next().value;
          if (first) memCacheRef.current.delete(first);
        }
        setRemoteTotal(js.data.total || 0);
        setRemoteItems(Array.isArray(js.data.items) ? js.data.items : []);
        setImportanceMax(js.data.page_importance_max || 0);
        if (Array.isArray(js.data.distinct_involved_agents)) {
          const uniq = Array.from(
            new Set<string>(js.data.distinct_involved_agents.filter(Boolean)),
          );
          uniq.sort((a, b) => a.localeCompare(b));
          setDistinctInvolved(uniq);
        } else setDistinctInvolved([]);
        if (js.data.etag_signature_components)
          setEtagDebug(js.data.etag_signature_components);
      })
      .catch((err) => console.warn("[MemoryAPI] error", err))
      .finally(() => setRemoteLoading(false));
  }, [
    active,
    agentId,
    memoryViewMode,
    memoryPage,
    pageSize,
    sortMode,
    sortOrder,
    memoryQuery,
    involvedFilter,
    apiBase,
  ]);

  const totalPages = useMemo(
    () =>
      pageSize === "all"
        ? 1
        : Math.max(1, Math.ceil(remoteTotal / (pageSize as number))),
    [pageSize, remoteTotal],
  );
  const safePage = Math.min(memoryPage, totalPages);
  const items = remoteItems;
  const maxVal = Math.max(0.001, importanceMax || 0.001);

  return {
    state: {
      memoryQuery,
      memoryViewMode,
      memoryPage: safePage,
      pageSize,
      sortMode,
      sortOrder,
      remoteTotal,
      remoteLoading,
      importanceMax,
      etagDebug,
      showDebug,
      distinctInvolved,
      involvedFilter,
    },
    setters: {
      setMemoryQuery,
      setMemoryViewMode,
      setMemoryPage,
      setPageSize,
      setSortMode,
      setSortOrder,
      setShowDebug,
      setInvolvedFilter,
    },
    computed: { totalPages, items, maxVal },
  };
}
