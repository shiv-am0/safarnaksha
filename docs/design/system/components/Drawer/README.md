The drawer holds a focused side task while the trip stays in view behind it.

- A bottom sheet on phones, a right-hand panel from 640px.
- Built on the native `<dialog>`: focus moves inside, the page behind is inert, Escape and a backdrop tap call `onClose`, and focus returns to the opener.
- `inline` renders it as a normal panel, for wide layouts or documentation.
