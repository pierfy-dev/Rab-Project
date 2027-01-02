# messaggi del modulo std::str: (inglese, italiano)
#
# ------ en
#
# messages of the std::str module: (English, Italian)

MESSAGES = {
    "was_moved": ("'{name}' was moved: it no longer has a value",
                  "'{name}' è stata spostata: non ha più un valore"),
    "moved_in_loop": ("'{name}' is moved inside a loop: use {name}.clone()",
                      "'{name}' viene spostata dentro un ciclo: usa {name}.clone()"),
    "only_strings": ("'{name}' is not a string: only strings have clone()",
                     "'{name}' non è una stringa: solo le stringhe hanno clone()"),
    "run_memory": ("error: out of memory", "errore: memoria esaurita"),
    "run_long": ("error: the text is too long", "errore: il testo è troppo lungo"),
    "string_return": ("functions cannot return strings yet",
                      "le funzioni non possono ancora restituire stringhe"),
    "only_str_params": ("only std::str (without size) can be passed or borrowed",
                        "si può passare o prestare solo std::str (senza dimensione)"),
    "needs_borrow": ("'{name}' borrows this text: write {mark} before the variable name",
                     "'{name}' prende questo testo in prestito: scrivi {mark} prima del nome"),
    "unwanted_borrow": ("'{name}' does not borrow this argument: remove & before '{variable}'",
                        "'{name}' non prende in prestito questo argomento: togli & da '{variable}'"),
    "borrow_only_call": ("& can only be used in the arguments of a function call",
                         "& si usa solo negli argomenti di una funzione"),
    "borrow_locked": ("'{name}' is locked: it cannot be lent with &open",
                      "'{name}' è locked: non si può prestare con &open"),
    "borrow_conflict": ("'{name}' cannot be lent and also changed or moved in the same call",
                        "'{name}' non si può prestare e insieme modificare o spostare nella stessa chiamata"),
    "move_borrowed": ("'{name}' is borrowed and cannot be moved: use {name}.clone()",
                      "'{name}' è in prestito e non si può spostare: usa {name}.clone()"),
    "string_array": ("arrays of strings are not supported yet",
                     "gli array di stringhe non ci sono ancora"),
    "text_too_long": ("this text expression is too long", "questo testo è troppo lungo"),
}