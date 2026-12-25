import { onBeforeUnmount, ref, watchPostEffect } from "vue";
import { useOfficerStore } from "@/stores/app";

/** A shared URL can open a record before its lazy-loaded parent has mounted. */
export function usePanelDialog() {
  const dialog=ref<HTMLDialogElement>();
  const officer=useOfficerStore();
  watchPostEffect(()=>{
    if (!officer.overlay && dialog.value && !dialog.value.open) dialog.value.showModal();
  });
  onBeforeUnmount(()=>dialog.value?.close());
  return dialog;
}
