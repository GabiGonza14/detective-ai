import { useEffect, useRef, useState } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  createNote,
  deleteNote,
  isNotFound,
  listNotes,
  updateNote,
} from "../api";
import type { Note } from "../api";

const MAX_NOTE_LENGTH = 500;

interface Props {
  gameId: string;
  closed?: boolean;
}

type Load = "loading" | "ready" | "failed" | "hidden";

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR_MESSAGE;
}

export default function NotesPanel({ gameId, closed = false }: Readonly<Props>) {
  const [load, setLoad] = useState<Load>("loading");
  const [notes, setNotes] = useState<Note[]>([]);
  const [draft, setDraft] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);

  useEffect(() => {
    let cancelled = false;
    listNotes(gameId).then(
      (result) => {
        if (cancelled) return;
        setNotes(result.notes);
        setLoad("ready");
      },
      (failure: unknown) => {
        if (cancelled) return;
        if (isNotFound(failure)) {
          setLoad("hidden");
          return;
        }
        setError(errorMessage(failure));
        setLoad("failed");
      },
    );
    return () => {
      cancelled = true;
    };
  }, [gameId]);

  function write(action: () => Promise<void>) {
    if (inFlight.current || closed) return;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    action()
      .catch((failure: unknown) => {
        setError(errorMessage(failure));
      })
      .finally(() => {
        inFlight.current = false;
        setBusy(false);
      });
  }

  function add() {
    write(async () => {
      const note = await createNote(gameId, draft);
      setNotes((current) => [...current, note]);
      setDraft("");
    });
  }

  function save(noteId: string) {
    write(async () => {
      const note = await updateNote(gameId, noteId, editDraft);
      setNotes((current) => current.map((n) => (n.id === noteId ? note : n)));
      setEditingId(null);
    });
  }

  function remove(noteId: string) {
    write(async () => {
      await deleteNote(gameId, noteId);
      setNotes((current) => current.filter((n) => n.id !== noteId));
      setConfirmId(null);
    });
  }

  if (load === "hidden") return null;

  return (
    <section aria-label="Notas" className="notes-panel">
      <h3>Notas</h3>
      {load === "loading" && <p className="muted">Cargando notas…</p>}
      {load === "ready" && notes.length === 0 && (
        <p className="muted">Todavía no has escrito notas.</p>
      )}
      {load === "ready" && notes.length > 0 && (
        <ul aria-label="Notas guardadas">
          {notes.map((note, position) => (
            <li key={note.id}>
              {editingId === note.id ? (
                <>
                  <textarea
                    aria-label="Editar nota"
                    maxLength={MAX_NOTE_LENGTH}
                    value={editDraft}
                    onChange={(event) => {
                      setEditDraft(event.target.value);
                    }}
                  />
                  <button
                    type="button"
                    className="button primary"
                    disabled={busy}
                    onClick={() => {
                      save(note.id);
                    }}
                  >
                    Guardar
                  </button>
                  <button
                    type="button"
                    className="button"
                    disabled={busy}
                    onClick={() => {
                      setEditingId(null);
                      setError(null);
                    }}
                  >
                    Cancelar
                  </button>
                </>
              ) : (
                <>
                  <span>{note.text}</span>
                  {!closed && confirmId === note.id && (
                    <>
                      {" "}
                      <span>¿Borrar esta nota?</span>
                      <button
                        type="button"
                        className="button primary"
                        disabled={busy}
                        onClick={() => {
                          remove(note.id);
                        }}
                      >
                        Confirmar
                      </button>
                      <button
                        type="button"
                        className="button"
                        disabled={busy}
                        onClick={() => {
                          setConfirmId(null);
                        }}
                      >
                        Cancelar
                      </button>
                    </>
                  )}
                  {!closed && confirmId !== note.id && (
                    <>
                      {" "}
                      <button
                        type="button"
                        className="button"
                        aria-label={`Editar nota ${String(position + 1)}`}
                        onClick={() => {
                          setEditingId(note.id);
                          setEditDraft(note.text);
                          setConfirmId(null);
                          setError(null);
                        }}
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        className="button"
                        aria-label={`Borrar nota ${String(position + 1)}`}
                        onClick={() => {
                          setConfirmId(note.id);
                          setError(null);
                        }}
                      >
                        Borrar
                      </button>
                    </>
                  )}
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {load === "ready" && !closed && (
        <div className="note-form">
          <textarea
            aria-label="Nueva nota"
            maxLength={MAX_NOTE_LENGTH}
            value={draft}
            onChange={(event) => {
              setDraft(event.target.value);
            }}
          />
          <span className="muted">{`${String(draft.length)}/${String(MAX_NOTE_LENGTH)}`}</span>
          <button
            type="button"
            className="button primary"
            disabled={busy}
            onClick={add}
          >
            Añadir nota
          </button>
        </div>
      )}
      {error !== null && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}
    </section>
  );
}
