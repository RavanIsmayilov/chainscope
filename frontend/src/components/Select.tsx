import { type KeyboardEvent, useId, useLayoutEffect, useRef, useState } from "react";

type Option = readonly [value: string, name: string];

interface Props {
  label: string;
  options: readonly Option[];
  value?: string;
  onChange?: (value: string) => void;
  /** Inside a form: the field name, and the value to start with. */
  name?: string;
  defaultValue?: string;
}

/** Browsers do not let CSS reach the open list of a native select. */
export function Select({ label, options, value, onChange, name, defaultValue }: Props) {
  const id = useId();
  const list = useRef<HTMLUListElement>(null);
  const typed = useRef({ text: "", at: 0 });
  const [own, setOwn] = useState(defaultValue ?? options[0]?.[0] ?? "");
  const [active, setActive] = useState<number | null>(null);
  const current = value ?? own;
  const selected = Math.max(
    0,
    options.findIndex(([v]) => v === current),
  );
  const open = active !== null;

  // Keeps the list inside the page and its margin.
  useLayoutEffect(() => {
    const box = list.current;
    if (!open || !box) return;
    const { right, bottom, height } = box.getBoundingClientRect();
    const field = box.parentElement!.getBoundingClientRect();
    box.classList.toggle("left", right > document.documentElement.clientWidth - 24);
    box.classList.toggle("up", bottom > window.innerHeight && field.top > height);
  }, [open]);
  useLayoutEffect(() => {
    if (active !== null) list.current?.children[active]?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const choose = (index: number) => {
    const next = options[index]?.[0];
    setActive(null);
    if (next === undefined || next === current) return;
    setOwn(next);
    onChange?.(next);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const last = options.length - 1;
    const from = active ?? selected;
    const moves: Record<string, number> = {
      ArrowDown: open ? Math.min(from + 1, last) : from,
      ArrowUp: open ? Math.max(from - 1, 0) : from,
      Home: 0,
      End: last,
    };
    const { key } = event;
    if (key in moves) setActive(moves[key]!);
    else if (key === "Escape" && open) setActive(null);
    else if (key === "Tab" && open) return choose(from);
    else if (key === "Enter" || (key === " " && !isTyping(typed.current))) {
      if (open) choose(from);
      else setActive(selected);
    } else if (key.length === 1) {
      const text = (isTyping(typed.current) ? typed.current.text : "") + key.toLowerCase();
      typed.current = { text, at: Date.now() };
      const match = options.findIndex(([, n]) => n.toLowerCase().startsWith(text));
      if (match >= 0) setActive(match);
    } else return;
    event.preventDefault();
  };

  return (
    <div className="select">
      <button
        type="button"
        role="combobox"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={id}
        aria-activedescendant={open ? `${id}-${active}` : undefined}
        onClick={() => setActive(open ? null : selected)}
        onKeyDown={onKeyDown}
        onBlur={() => setActive(null)}
      >
        {options[selected]?.[1]}
      </button>
      {open && (
        // The focus stays on the button, so a press here must not take it away.
        <ul id={id} ref={list} role="listbox" aria-label={label} onMouseDown={(e) => e.preventDefault()}>
          {options.map(([v, text], index) => (
            <li
              key={v}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === selected}
              className={index === active ? "active" : undefined}
              onMouseMove={() => index !== active && setActive(index)}
              onClick={() => choose(index)}
            >
              {text}
            </li>
          ))}
        </ul>
      )}
      {name && <input type="hidden" name={name} value={current} />}
    </div>
  );
}

function isTyping({ text, at }: { text: string; at: number }) {
  return text !== "" && Date.now() - at < 600;
}
