.pragma library

// Pure list logic: folding, matching, highlighting and building the rows the
// panel shows. No QML types, so tests/rows.test.mjs can run it in Node.

// Lower case without accents, one output unit per input unit, so positions in
// the folded text are positions in the original.
function fold(text) {
  var source = String(text || "")
  var out = ""
  for (var i = 0; i < source.length; i++) {
    var unit = source.charAt(i)
    if (unit > "\u007f") {
      var base = unit.normalize("NFD").charAt(0)
      if (base) unit = base
    }
    var lower = unit.toLowerCase()
    out += lower.length === 1 ? lower : unit
  }
  return out
}

function tokens(query) {
  return fold(query).split(/\s+/).filter(function (t) { return t.length > 0 })
}

// Every word must be somewhere: in the title, the domain or the profile name.
function matches(tab, label, words) {
  for (var i = 0; i < words.length; i++) {
    if (tab.foldedTitle.indexOf(words[i]) === -1 && tab.foldedHost.indexOf(words[i]) === -1
        && label.indexOf(words[i]) === -1) return false
  }
  return true
}

// Merged [start, end) spans of the words inside a folded text.
function spans(folded, words) {
  var found = []
  for (var i = 0; i < words.length; i++) {
    var at = folded.indexOf(words[i])
    while (at !== -1) {
      found.push([at, at + words[i].length])
      at = folded.indexOf(words[i], at + words[i].length)
    }
  }
  found.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1] })
  var merged = []
  for (var j = 0; j < found.length; j++) {
    var last = merged[merged.length - 1]
    if (last && found[j][0] <= last[1]) last[1] = Math.max(last[1], found[j][1])
    else merged.push(found[j])
  }
  return merged
}

function prepare(session) {
  session.foldedName = fold(session.profile.name)
  for (var i = 0; i < session.tabs.length; i++) {
    session.tabs[i].foldedTitle = fold(session.tabs[i].title)
    session.tabs[i].foldedHost = fold(session.tabs[i].host)
  }
  return session
}

// Oldest profile first, so groups keep their place when others come and go.
function order(sessions) {
  return sessions.slice().sort(function (a, b) {
    return a.profile.created - b.profile.created || (a.key < b.key ? -1 : a.key > b.key ? 1 : a.order - b.order)
  })
}

// { rows, tabs }: group and tab rows in display order. `collapsed` maps group
// keys the user folded; `folded` does the same for the current search or profile chip only.
function build(sessions, query, filter, collapsed, folded) {
  var words = tokens(query)
  var rows = []
  var count = 0
  for (var i = 0; i < sessions.length; i++) {
    var session = sessions[i]
    if (filter && session.key !== filter) continue
    var shown = words.length === 0 ? session.tabs : session.tabs.filter(function (tab) {
      return matches(tab, session.foldedName, words)
    })
    if (words.length > 0 && shown.length === 0) continue
    var closed = words.length > 0 || filter ? !!folded[session.key] : !!collapsed[session.key]
    rows.push({ kind: "group", key: "g:" + session.key, group: session.key, profile: session.profile,
                count: shown.length, closed: closed, first: rows.length === 0, truncated: session.truncated })
    count += shown.length
    if (closed) continue
    for (var j = 0; j < shown.length; j++) {
      rows.push({ kind: "tab", key: "t:" + session.id + ":" + shown[j].id, session: session.id,
                  group: session.key, tab: shown[j], can: session.can || [], last: j === shown.length - 1 })
    }
  }
  return { rows: rows, count: count, words: words }
}

// The next tab row from an index, skipping headers. -1 when there is none.
function step(rows, from, direction) {
  for (var i = from + direction; i >= 0 && i < rows.length; i += direction)
    if (rows[i].kind === "tab") return i
  return -1
}

function indexOfKey(rows, key) {
  if (!key) return -1
  for (var i = 0; i < rows.length; i++) if (rows[i].key === key) return i
  return -1
}
