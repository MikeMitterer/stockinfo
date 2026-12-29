import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../../src/api/client'
import { useBackups } from '../../src/composables/useBackups'
import type { BackupList } from '../../src/types'
import { deferred } from '../fixtures/deferred'

function listing(keep: number): BackupList {
  return { fingerprint: 'abc', pending_restore: null, restore_error: null, keep, backups: [] }
}

beforeEach(() => {
  vi.restoreAllMocks()
})

describe('useBackups', () => {
  it('verwirft eine späte Antwort, wenn schon neu geladen wurde', async () => {
    const early = deferred<BackupList>()
    const late = deferred<BackupList>()
    vi.spyOn(apiClient, 'get').mockReturnValueOnce(early.promise).mockReturnValueOnce(late.promise)
    const { data, loading, load } = useBackups()

    const first = load()
    const second = load()
    late.resolve(listing(2))
    await second
    early.resolve(listing(1))
    await first

    expect(data.value?.keep).toBe(2)
    expect(loading.value).toBe(false)
  })

  it('lädt nach dem Anlegen neu', async () => {
    vi.spyOn(apiClient, 'post').mockResolvedValue({})
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(listing(3))
    const { data, loading, error, create } = useBackups()

    await create()

    expect(get).toHaveBeenCalledTimes(1)
    expect(data.value?.keep).toBe(3)
    expect(error.value).toBeNull()
    expect(loading.value).toBe(false)
  })

  it('behält die Meldung eines gescheiterten Anlegens, statt neu zu laden', async () => {
    vi.spyOn(apiClient, 'post').mockRejectedValue(new Error('boom'))
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(listing(3))
    const { error, loading, create } = useBackups()

    await create()

    expect(get).not.toHaveBeenCalled()
    expect(error.value).not.toBeNull()
    expect(loading.value).toBe(false)
  })

  it('sperrt vom Klick bis zur neuen Liste durchgehend', async () => {
    const posted = deferred<unknown>()
    const listed = deferred<BackupList>()
    vi.spyOn(apiClient, 'post').mockReturnValue(posted.promise)
    vi.spyOn(apiClient, 'get').mockReturnValue(listed.promise)
    const { loading, create } = useBackups()

    const running = create()
    expect(loading.value).toBe(true)
    posted.resolve({})
    await vi.waitFor(() => expect(apiClient.get).toHaveBeenCalled())
    expect(loading.value).toBe(true)
    listed.resolve(listing(1))
    await running
    expect(loading.value).toBe(false)
  })

  it('meldet, ob das Einspielen angenommen wurde', async () => {
    const post = vi.spyOn(apiClient, 'post').mockRejectedValueOnce(new Error('boom'))
    vi.spyOn(apiClient, 'get').mockResolvedValue(listing(1))
    const { error, restore } = useBackups()

    expect(await restore('a.db', false)).toBe(false)
    expect(error.value).not.toBeNull()

    post.mockResolvedValueOnce({})
    expect(await restore('a.db', true)).toBe(true)
    expect(error.value).toBeNull()
  })

  it('räumt die Meldung des vorigen Vorgangs beim nächsten weg', async () => {
    vi.spyOn(apiClient, 'post').mockRejectedValueOnce(new Error('boom')).mockResolvedValue({})
    vi.spyOn(apiClient, 'get').mockResolvedValue(listing(1))
    const { error, create, restore } = useBackups()

    await restore('a.db', false)
    expect(error.value).not.toBeNull()
    await create()
    expect(error.value).toBeNull()
  })
})
