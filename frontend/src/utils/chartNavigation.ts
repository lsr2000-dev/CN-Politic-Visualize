/** Return undefined for keys belonging to the browser, or when there are no items. */
export function chartIndex(event: Pick<KeyboardEvent,"key"|"altKey"|"metaKey"|"ctrlKey"|"shiftKey">,
  current: number, length: number, vertical = false) {
  if (!length || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
  switch (event.key) {
    case "Home": return 0;
    case "End": return length-1;
    case "ArrowUp": if (!vertical) return;
      return Math.max(0,current-1);
    case "ArrowDown": if (!vertical) return;
      return Math.min(length-1,current+1);
    case "ArrowLeft": return Math.max(0,current-1);
    case "ArrowRight": return Math.min(length-1,current+1);
  }
}

export function focusChartItem(event: KeyboardEvent, container: HTMLElement, selector: string) {
  const items = container.querySelectorAll<HTMLElement | SVGElement>(selector);
  const index = Array.from(items).findIndex(el=>el===event.currentTarget);
  if (index<0) return;
  const next = chartIndex(event,index,items.length,true);
  if (next===undefined) return;
  event.preventDefault();
  event.stopPropagation();
  items[next].focus({preventScroll:true});
  // SVG relations use the canvas camera instead of document scrolling.
  if (items[next] instanceof HTMLElement)
    items[next].scrollIntoView({block:"nearest",inline:"nearest"});
}
