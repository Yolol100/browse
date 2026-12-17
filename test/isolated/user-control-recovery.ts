import { beforeEach, describe, expect, test } from "bun:test"
import { installChrome } from "../chrome-stub"

const stub = installChrome()

describe("durable user-control recovery", () => {
  test("a fresh service-worker module restores paused tabs and fails closed for explicit human return", async () => {
    const first = await import("../../src/background/user-control")
    await stub.chrome.storage.local.set({
      browseUserControlStateV1: {
        version: 1,
        windows: [{
          windowId: 501,
          sourceTabId: 502,
          pausedTabIds: [503, 504],
          explicitReturnTabIds: [],
          updatedAt: Date.now(),
        }],
      },
    })

    // A distinct module instance models a restarted MV3 service worker with empty JS globals.
    const restartedPath = "../../src/background/user-control?service-worker-restart"
    const restarted = await import(restartedPath)
    const restored = await restarted.restoreDurableState()
    expect(restored).toHaveLength(1)
    expect(restored[0]).toMatchObject({ windowId: 501, sourceTabId: 502, pausedTabIds: [503, 504] })
    expect(restarted.isPaused(503)).toBe(true)
    expect(restarted.isPaused(504)).toBe(true)
    expect(restarted.requiresExplicitReturn(503)).toBe(true)

    let continued = false
    const pending = restarted.waitUntilResumed(503, false).then(() => { continued = true })
    await Bun.sleep(5)
    expect(continued).toBe(false)
    expect(restarted.resumeIfSafe(503)).toBe(false)
    expect(restarted.requiresExplicitReturn(503)).toBe(true)
    expect(restarted.resume(503)).toBe(true)
    await pending
    expect(continued).toBe(true)

    await restarted.clearWindowState(501)
    expect((await stub.chrome.storage.local.get("browseUserControlStateV1")).browseUserControlStateV1).toEqual({
      version: 1,
      windows: [],
    })
  })

  test("expired and malformed persisted checkpoints are discarded", async () => {
    await stub.chrome.storage.local.set({
      browseUserControlStateV1: {
        version: 1,
        windows: [
          { windowId: 601, sourceTabId: 602, pausedTabIds: [603], explicitReturnTabIds: [], updatedAt: Date.now() - 8 * 24 * 60 * 60 * 1000 },
          { windowId: "bad", sourceTabId: 1, pausedTabIds: ["bad"], explicitReturnTabIds: [], updatedAt: Date.now() },
        ],
      },
    })
    const restartedPath = "../../src/background/user-control?expired-checkpoint"
    const restarted = await import(restartedPath)
    expect(await restarted.restoreDurableState()).toEqual([])
    expect(restarted.isPaused(603)).toBe(false)
  })
})