import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { internalLinkProps } from './internalLink';

afterEach(cleanup);

it('preserves ordinary and keyboard activation arguments, and forwards Ctrl/middle without a right-click action', async () => {
  const open = vi.fn();
  render(<button {...internalLinkProps(open, 'exact-reference')}>Open result</button>);
  const link = screen.getByRole('button');
  fireEvent.click(link);
  expect(open).toHaveBeenLastCalledWith('exact-reference');
  link.focus();
  await userEvent.keyboard('{Enter}');
  expect(open).toHaveBeenLastCalledWith('exact-reference');
  fireEvent.click(link, { ctrlKey: true });
  expect(open).toHaveBeenLastCalledWith('exact-reference', expect.objectContaining({ ctrlKey: true, button: 0 }));
  fireEvent(link, new MouseEvent('auxclick', { button: 1, bubbles: true, cancelable: true }));
  expect(open).toHaveBeenLastCalledWith('exact-reference', expect.objectContaining({ button: 1 }));
  const count = open.mock.calls.length;
  fireEvent(link, new MouseEvent('auxclick', { button: 2, bubbles: true }));
  expect(open).toHaveBeenCalledTimes(count);
});
