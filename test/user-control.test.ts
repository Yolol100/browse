import { afterEach, describe, expect, test } from "bun:test"
import * as UserControl from "../src/background/user-control"

const tabs = [91001, 91002]

afterEach(() => tabs.forEach((tabId) => UserControl.forget(tabId)))

describe("user control gate", () => {
  test("pauses a tab's next browser command until the user is idle", async () => {
    expect(UserControl.pause(tabs[0]!)).toBe(true)
    let resumed = false
    const waiting = UserControl.waitUntilResumed(tabs[0]!, true).then(() => { resumed = true })
    await Bun.sleep(5)
    expect(resumed).toBe(false)
    expect(UserControl.resumeIfSafe(tabs[0]!)).toBe(true)
    await waiting
    expect(resumed).toBe(true)
    expect(UserControl.isPaused(tabs[0]!)).toBe(false)
  })

  test("side-effecting commands require an explicit toolbar return after takeover", async () => {
    UserControl.pause(tabs[0]!)
    let resumed = false
    const waiting = UserControl.waitUntilResumed(tabs[0]!, false).then(() => { resumed = true })
    await Bun.sleep(5)
    expect(UserControl.requiresExplicitReturn(tabs[0]!)).toBe(true)
    expect(UserControl.resumeIfSafe(tabs[0]!)).toBe(false)
    expect(resumed).toBe(false)
    expect(UserControl.resume(tabs[0]!)).toBe(true)
    await waiting
    expect(resumed).toBe(true)
  })

  test("multiple commands wait on the same pause and all resume together", async () => {
    UserControl.pause(tabs[0]!)
    const settled: number[] = []
    const first = UserControl.waitUntilResumed(tabs[0]!, true).then(() => settled.push(1))
    const second = UserControl.waitUntilResumed(tabs[0]!, true).then(() => settled.push(2))
    await Bun.sleep(5)
    expect(settled).toEqual([])
    UserControl.resume(tabs[0]!)
    await Promise.all([first, second])
    expect(settled.sort()).toEqual([1, 2])
  })

  test("pauses are isolated by tab and repeated activity does not reset waiters", async () => {
    UserControl.pause(tabs[0]!)
    UserControl.pause(tabs[0]!)
    let otherSettled = false
    await UserControl.waitUntilResumed(tabs[1]!, true)
    otherSettled = true
    expect(otherSettled).toBe(true)
    expect(UserControl.isPaused(tabs[0]!)).toBe(true)
  })

  test("programmatic focus is suppressed only for its own short window", () => {
    UserControl.markProgrammaticFocus(910, 1000)
    expect(UserControl.isProgrammaticFocus(910)).toBe(true)
    expect(UserControl.isProgrammaticFocus(911)).toBe(false)
    expect(UserControl.isProgrammaticFocus(910, Date.now() + 1001)).toBe(false)
  })

  test("one active content-script watcher is bound to each window and stale idle tokens are rejected", () => {
    const first = UserControl.beginWatch(910, 91001)
    expect(UserControl.acceptsWatch(910, 91001, first.token)).toBe(true)
    const second = UserControl.beginWatch(910, 91002)
    expect(second.previous).toEqual({ tabId: 91001, token: first.token })
    expect(UserControl.acceptsWatch(910, 91001, first.token)).toBe(false)
    expect(UserControl.acceptsWatch(910, 91002, second.token)).toBe(true)
    expect(UserControl.acceptActivitySequence(910, 91002, second.token, 10)).toBe(true)
    expect(UserControl.acceptActivitySequence(910, 91002, second.token, 9)).toBe(false)
    expect(UserControl.acceptActivitySequence(910, 91002, second.token, 11)).toBe(true)
    expect(UserControl.endWatch(910, first.token)).toBeUndefined()
    expect(UserControl.endWatch(910, second.token)).toEqual({ tabId: 91002, token: second.token })
    expect(UserControl.acceptsWatch(910, 91002, second.token)).toBe(false)
  })

  test("only an explicit read-only CDP allowlist may resume automatically", () => {
    for (const method of ["DOM.getDocument", "DOM.querySelector", "Page.getFrameTree", "Page.captureScreenshot", "Runtime.getProperties"]) {
      expect(UserControl.canAutoResumeCommand(method)).toBe(true)
    }
    for (const method of ["Input.dispatchMouseEvent", "Input.dispatchKeyEvent", "Page.navigate", "Runtime.evaluate", "DOM.setAttributeValue", "Network.setCookie"]) {
      expect(UserControl.canAutoResumeCommand(method)).toBe(false)
    }
  })
})
