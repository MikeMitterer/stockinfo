import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import JsonModal from '../../src/components/JsonModal.vue'
import { i18n } from '../../src/i18n'
import * as clipboard from '../../src/utils/clipboard'
import { makeInstrument } from '../fixtures/instrument'

beforeEach(() => {
  i18n.global.locale.value = 'de'
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"price": 1}', { status: 200 })))
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

it.each(['json.copyUrl', 'json.copyJson'] as const)('meldet ein gescheitertes Kopieren (%s)', async (label) => {
  vi.spyOn(clipboard, 'copyText').mockResolvedValue(false)
  const wrapper = mount(JsonModal, {
    props: { item: null }, global: { plugins: [i18n], stubs: { teleport: true } },
  })
  await wrapper.setProps({ item: makeInstrument() })
  await flushPromises()
  expect(wrapper.text()).not.toContain(i18n.global.t('copy.failed'))

  await wrapper.findAll('button').find((button) => button.text() === i18n.global.t(label))!.trigger('click')
  await flushPromises()

  expect(wrapper.get('[role=status]').text()).toBe(i18n.global.t('copy.failed'))
  wrapper.unmount()
})
