import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import NodeInspector from './NodeInspector';
import { graph, progress, result } from './fixtures';

afterEach(cleanup);

describe('frozen node inspector', () => {
  it('keeps a completed draft distinct from accepted results and disables authorship', () => {
    render(<NodeInspector node={progress} recipe={graph.recipe} runNode={progress} readOnly onChange={vi.fn()} onOpenReference={vi.fn()} />);
    expect(screen.getByText('Person · completed')).toBeInTheDocument();
    expect(screen.queryByText(/accepted/i)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Open exact model result' })).toBeEnabled();
    expect(screen.getByLabelText('Declared tools')).toHaveAttribute('readonly');
    expect(screen.queryByRole('button', { name: 'Remove function' })).not.toBeInTheDocument();
  });
  it('lets a newly authored function receive named bindings before graph validation', () => {
    const onChange = vi.fn();
    const recipe = { ...graph.recipe, steps: [...graph.recipe.steps, { id: 'new_edit', kind: 'edit', inputs: {} }] };
    render(<NodeInspector stepId="new_edit" spec={{ kind: 'edit', mode: 'human', output: 'target', needs: [], inputs: { target: { types: ['model'], required: true } } }}
      graph={graph} recipe={recipe} readOnly={false} onChange={onChange} onOpenReference={vi.fn()} />);
    expect(screen.getByText('new_edit')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: /target/ })).toHaveTextContent('external.prior');
    expect(screen.getByRole('button', { name: 'Remove function' })).toBeEnabled();
  });
});

it('forwards modified activation of an exact saved input without changing the recipe', () => {
  const open = vi.fn();
  const change = vi.fn();
  render(<NodeInspector node={graph.nodes[0]} recipe={graph.recipe} readOnly onChange={change} onOpenReference={open} />);
  const link = screen.getByRole('button', { name: 'Open frozen result' });
  fireEvent.click(link);
  expect(open).toHaveBeenLastCalledWith(result);
  fireEvent.click(link, { ctrlKey: true });
  expect(open).toHaveBeenLastCalledWith(result, expect.objectContaining({ ctrlKey: true }));
  fireEvent(link, new MouseEvent('auxclick', { button: 1, bubbles: true }));
  expect(open).toHaveBeenLastCalledWith(result, expect.objectContaining({ button: 1 }));
  expect(change).not.toHaveBeenCalled();
});
