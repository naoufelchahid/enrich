import { useEffect, useRef, useState } from "react";
import { direction } from "../criteria";

export function MultipleChoice({
  field,
  label,
  options,
  selected,
  toggle,
  placeholder,
}: {
  field: string;
  placeholder?: string;
  label: string;
  options: string[];
  selected: string[];
  toggle: (value: string) => void;
}) {
  const direct = [
    "email_status",
    "contact_location",
    "contact_not_location",
  ].includes(field);
  const searchable = field.endsWith("industry");
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [active, setActive] = useState("");
  const pendingFocus = useRef<string | null>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const boxes = useRef<Record<string, HTMLInputElement | null>>({});
  const removals = useRef<Record<string, HTMLButtonElement | null>>({});
  const visible = options.filter((option) =>
    option.toLowerCase().includes(query.toLowerCase()),
  );
  const first = visible.includes(active) ? active : visible[0];
  const tags = expanded ? selected : selected.slice(0, 3);
  const count =
    selected.length + (selected.length === 1 ? " sélection" : " sélections");
  useEffect(() => {
    if (open) (search.current ?? boxes.current[active])?.focus?.();
  }, [open]);
  useEffect(() => {
    if (pendingFocus.current !== null) {
      (removals.current[pendingFocus.current] ?? trigger.current)?.focus?.();
      pendingFocus.current = null;
    }
  }, [selected]);
  function close() {
    setOpen(false);
    trigger.current?.focus?.();
  }
  return (
    <div
      className="campaign-field"
      role="group"
      aria-labelledby={field + "-label"}
    >
      <span className="campaign-label" id={field + "-label"}>
        {label}
      </span>
      {direction(label) && <small>{direction(label)}</small>}
      {!direct && (
        <button
          className="ev-btn"
          type="button"
          id={field}
          ref={trigger}
          aria-labelledby={field + "-label " + field + "-summary"}
          aria-expanded={open ? "true" : "false"}
          aria-controls={field + "-options"}
          onClick={() => {
            if (open) return close();
            setQuery("");
            setActive(selected[0] ?? options[0]);
            setOpen(true);
          }}
        >
          <span id={field + "-summary"}>
            {selected.length
              ? count
              : searchable
                ? "Choisir des secteurs"
                : (placeholder ?? "Choisir des valeurs")}
          </span>{" "}
          <span aria-hidden="true">⌄</span>
        </button>
      )}
      {(direct || open) && (
        <div
          id={field + "-options"}
          className={direct ? "" : "campaign-options"}
          onKeyDown={(e) => {
            if (open && e.key === "Escape") {
              e.preventDefault();
              close();
            }
          }}
        >
          {searchable && (
            <label>
              Rechercher un secteur
              <input
                className="ev-input"
                type="search"
                ref={search}
                value={query}
                onInput={(e) => setQuery(e.currentTarget.value)}
              />
            </label>
          )}
          {!direct && <small role="status">{count}</small>}
          {!visible.length && (
            <div>
              Aucun secteur trouvé{" "}
              <button
                className="ev-btn"
                type="button"
                onClick={() => {
                  setQuery("");
                  search.current?.focus?.();
                }}
              >
                Effacer la recherche
              </button>
            </div>
          )}
          <div className="campaign-options-list">
            {visible.map((value, index) => (
              <label key={value} className="campaign-option">
                <input
                  className="ev-checkbox ev-checkbox-primary"
                  type="checkbox"
                  value={value}
                  ref={(el) => {
                    boxes.current[value] = el;
                  }}
                  checked={selected.includes(value)}
                  tabIndex={
                    direct || !trigger.current?.focus || first === value
                      ? 0
                      : -1
                  }
                  onFocus={() => setActive(value)}
                  onChange={() => toggle(value)}
                  onKeyDown={(e) => {
                    if (direct || !["ArrowDown", "ArrowUp"].includes(e.key))
                      return;
                    e.preventDefault();
                    const next =
                      visible[
                        (index +
                          (e.key === "ArrowDown" ? 1 : -1) +
                          visible.length) %
                          visible.length
                      ];
                    boxes.current[next]?.focus?.();
                  }}
                />
                {value}
              </label>
            ))}
          </div>
          {!direct && (
            <button
              className="ev-btn ev-btn-ghost campaign-quiet"
              type="button"
              onClick={close}
            >
              Fermer
            </button>
          )}
        </div>
      )}
      {!direct && !!selected.length && (
        <div className="campaign-tags">
          {tags.map((value, index) => (
            <span className="ev-badge" key={index}>
              {value}
              <button
                className="ev-btn ev-btn-ghost"
                type="button"
                aria-label={"Retirer " + value}
                ref={(el) => {
                  removals.current[value] = el;
                }}
                onClick={() => {
                  pendingFocus.current = selected[index + 1] ?? "";
                  toggle(value);
                  if (selected.length <= 4) setExpanded(false);
                }}
              >
                ×
              </button>
            </span>
          ))}
          {selected.length > 3 && (
            <button
              className="ev-btn"
              type="button"
              aria-expanded={expanded ? "true" : "false"}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? "Réduire" : "+" + (selected.length - 3) + " autres"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
