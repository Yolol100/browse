/**
 * Per-tab gate for browser commands while a person is actively using the browser.
 * A paused command stays pending and resumes only after the content script reports an idle window.
 */
const pausedTabs = new Set<number>()
const explicitReturnTabs = new Set<number>()
const waiters = new Map<number, Set<() => void>>()
const programmaticFocusUntil = new Map<number, number>()
const watchesByWindow = new Map<number, { tabId: number; token: string }>()
const activitySequencesByWindow = new Map<number, number>()
let watchSequence = 0

export function beginWatch(windowId: number, tabId: number): { tabId: number; token: string; previous?: { tabId: number; token: string } } {
  const previous = watchesByWindow.get(windowId)
  if (previous?.tabId === tabId) return previous
  const next = { tabId, token: `${windowId}-${++watchSequence}-${Date.now()}` }
  watchesByWindow.set(windowId, next)
  activitySequencesByWindow.set(windowId, -1)
  return { ...next, ...(previous ? { previous } : {}) }
}

export function currentWatch(windowId: number): { tabId: number; token: string } | undefined {
  return watchesByWindow.get(windowId)
}

export function acceptsWatch(windowId: number, tabId: number, token: string): boolean {
  const current = watchesByWindow.get(windowId)
  return current?.tabId === tabId && current.token === token
}

export function acceptActivitySequence(windowId: number, tabId: number, token: string, sequence: number): boolean {
  if (!Number.isSafeInteger(sequence) || sequence < 0 || !acceptsWatch(windowId, tabId, token)) return false
  const previous = activitySequencesByWindow.get(windowId) ?? -1
  if (sequence < previous) return false
  activitySequencesByWindow.set(windowId, sequence)
  return true
}

export function endWatch(windowId: number, token?: string): { tabId: number; token: string } | undefined {
  const current = watchesByWindow.get(windowId)
  if (!current || (token !== undefined && current.token !== token)) return undefined
  watchesByWindow.delete(windowId)
  activitySequencesByWindow.delete(windowId)
  return current
}

export function pause(tabId: number): boolean {
  if (pausedTabs.has(tabId)) return false
  pausedTabs.add(tabId)
  return true
}

export function resume(tabId: number): boolean {
  if (!pausedTabs.delete(tabId)) return false
  explicitReturnTabs.delete(tabId)
  const pending = waiters.get(tabId)
  waiters.delete(tabId)
  pending?.forEach((resolve) => resolve())
  return true
}

export function resumeIfSafe(tabId: number): boolean {
  if (explicitReturnTabs.has(tabId)) return false
  return resume(tabId)
}

export function requiresExplicitReturn(tabId: number): boolean {
  return explicitReturnTabs.has(tabId)
}

export function isPaused(tabId: number): boolean {
  return pausedTabs.has(tabId)
}

export async function waitUntilResumed(tabId: number, autoResumeAllowed: boolean): Promise<void> {
  if (pausedTabs.has(tabId) && !autoResumeAllowed) explicitReturnTabs.add(tabId)
  while (pausedTabs.has(tabId)) {
    await new Promise<void>((resolve) => {
      const pending = waiters.get(tabId) ?? new Set<() => void>()
      pending.add(resolve)
      waiters.set(tabId, pending)
      // Close the race where resume happened between the loop check and waiter registration.
      if (!pausedTabs.has(tabId)) {
        pending.delete(resolve)
        if (!pending.size) waiters.delete(tabId)
        resolve()
      }
    })
  }
}

export function markProgrammaticFocus(windowId: number, durationMs = 750): void {
  programmaticFocusUntil.set(windowId, Date.now() + durationMs)
}

export function isProgrammaticFocus(windowId: number, now = Date.now()): boolean {
  const until = programmaticFocusUntil.get(windowId)
  if (until === undefined) return false
  if (until < now) {
    programmaticFocusUntil.delete(windowId)
    return false
  }
  return true
}

export function forget(tabId: number): { windowId: number; token: string } | undefined {
  resume(tabId)
  for (const [windowId, watch] of watchesByWindow) {
    if (watch.tabId === tabId) {
      watchesByWindow.delete(windowId)
      activitySequencesByWindow.delete(windowId)
      return { windowId, token: watch.token }
    }
  }
  return undefined
}

const AUTO_RESUME_READ_ONLY_PREFIXES = [
  "Accessibility.get",
  "Browser.get",
  "CSS.get",
  "DOM.get",
  "DOM.query",
  "DOM.describe",
  "DOM.resolve",
  "DOM.request",
  "Network.get",
  "Page.get",
  "Page.captureScreenshot",
  "Performance.get",
  "Runtime.get",
  "SystemInfo.get",
  "Target.get",
] as const

/** Only explicitly read-only CDP commands may resume automatically after the user goes idle. */
export function canAutoResumeCommand(method: string): boolean {
  return AUTO_RESUME_READ_ONLY_PREFIXES.some((prefix) => method.startsWith(prefix))
}
