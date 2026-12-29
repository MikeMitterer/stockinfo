import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'

import LinksPanel from '../../src/components/LinksPanel.vue'
import { i18n } from '../../src/i18n'

it('nennt die Basisadresse, auch wenn API und Dashboard denselben Ursprung haben', () => {
  const wrapper = mount(LinksPanel, { global: { plugins: [i18n] } })

  expect(wrapper.get('.base code').text()).toBe(`${window.location.origin}/`)
})
