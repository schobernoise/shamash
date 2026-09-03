/**
 * A minimal reusable modal, built on the native `<dialog>` element.
 *
 * Nothing like this existed before the creation flows needed it (confirmed
 * by grep -- no "dialog"/"modal"/"popover" anywhere in `frontend/src`). The
 * native element gives focus-trapping and Escape-to-close for free, so the
 * only glue code needed is calling `showModal()`/`close()` to keep it in
 * sync with `open`.
 */
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

export function Dialog({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      ref={ref}
      className="dialog"
      onClose={onClose}
      onCancel={onClose}
      // Clicking the backdrop lands on the <dialog> itself (its children
      // catch the click first), so this only fires for an outside click.
      onClick={(event) => {
        if (event.target === ref.current) onClose();
      }}
    >
      <header>
        <span className="type">{title}</span>
        <span className="spacer" />
        <button className="btn" onClick={onClose}>
          close
        </button>
      </header>
      <div className="dialog-body">{children}</div>
    </dialog>
  );
}
