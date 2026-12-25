import { onScopeDispose, shallowRef, ref } from "vue";

// Each mounted drill-down owns its request, so a later response cannot overwrite another record.
export function useDetailRecord<T>(fetchRecord:(signal:AbortSignal)=>Promise<T>) {
  const data=shallowRef<T>();
  const loading=ref(false);
  const error=ref("");
  let pending:AbortController | undefined;
  async function load() {
    pending?.abort();
    const controller=new AbortController();
    pending=controller;
    loading.value=true;
    error.value="";
    try {
      const result=await fetchRecord(controller.signal);
      if (!controller.signal.aborted) data.value=result;
    } catch (e) {
      if (!controller.signal.aborted) error.value=e instanceof Error?e.message:"资料加载失败";
    } finally {
      if (!controller.signal.aborted) loading.value=false;
    }
  }
  onScopeDispose(()=>pending?.abort());
  void load();
  return { data, loading, error, load };
}
