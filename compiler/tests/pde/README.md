# Fields on meshes: manufactured solutions

`numeric/pde` is held to each scheme's order by manufactured solutions: a
field chosen in advance, its source and boundary values computed from it,
solved on two meshes a refinement apart. The order observed is the base-2
logarithm of the ratio of the two errors, and each fixture holds it within
a quarter of the scheme's order and exits 42 when every check holds.

The field is `φ = sin(πx)·cos(πy)·cos(πz/2) + x·y`, in as many variables as
the space has. A time order is measured on a field the spatial schemes hold
exactly, so that the error measured is the time step's: `e^-t·(x² + y²)` on
the grid, whose differences are exact for a quadratic, and the linear field
`e^-t·(1 + 2x − y)` on the mesh, which the corrected diffusion and the
least-squares gradient hold exactly.

The routines use only IEEE arithmetic and `core/math`, so every target
computes the same bits and the same errors. The schemes were first written
in Python with NumPy and SciPy, and each fixture's errors agree with that
reference's to four digits.

## The fixtures

| fixture | what it holds |
|---|---|
| `runtime/pde-grid` | finite differences on grids of one, two and three dimensions at f64 and f32: diffusion with values on every side and with gradients on the upper sides, convection central and upwind, and time by implicit Euler, Crank–Nicolson and `numeric/ode`'s classical Runge–Kutta method |
| `runtime/pde-polygons` | finite volumes at f64 on the unit square in n by n squares, every other one split into two triangles, its points moved by `x + s, y + 0.8s` with `s = 0.06·sin(2πx)·sin(2πy)`: the geometry, a collapsed mesh and an L-shaped cell refused as degenerate, both gradients, Gauss's exact on unmoved squares, diffusion with mixed conditions, convection both ways, the explicit forms against the system's rate, time by implicit Euler and Crank–Nicolson, and a linear solution on eight triangles at f32 |
| `runtime/pde-polyhedra` | the same at f64 on the unit cube in n³ boxes, every other column's boxes split into two triangular prisms, its points moved by `x + s, y + 0.8s, z + 0.6s` with `s = 0.06·sin(2πx)·sin(2πy)·sin(2πz)`: the geometry, the gradient, diffusion and convection both ways |
| `runtime/library-shared-pde` | the module's small consumer at f32, which fits Cortex-M0: a linear profile on a grid of 5 by 5 nodes by conjugate gradients |
| `runtime/example-heat-and-transport` | the program in `examples.md`: heat through a plate by `numeric/ode`'s Dormand–Prince method, and dye along a channel of triangles |

## Orders observed

The grid's error is the largest over the nodes; a mesh's is the root mean
square over the cells weighted by their volumes, since a single boundary
cell decides the largest error of a skewed mesh. Coarse and fine are the
meshes of the fixture's comment: 16 and 32 nodes an axis on the grid, 8
and 16 in three dimensions, 9 nodes and 10 or 20 steps for the time orders,
and 5 nodes for the method of lines; 16 and 32 squares a side for the
polygons and 6 and 12 boxes for the polyhedra.

| fixture | check | scheme's order | coarse error | fine error | observed |
|---|---|---|---|---|---|
| `pde-grid`, f64 | one dimension, values | 2 | 3.6434e-3 | 8.5519e-4 | 2.091 |
| | one dimension, gradient on the upper side | 2 | 1.1492e-2 | 2.6892e-3 | 2.095 |
| | two dimensions, values | 2 | 1.2218e-3 | 2.8754e-4 | 2.087 |
| | two dimensions, gradients on the upper sides | 2 | 3.3636e-3 | 7.8740e-4 | 2.095 |
| | three dimensions, values | 2 | 3.7361e-3 | 9.2371e-4 | 2.016 |
| | three dimensions, gradients on the upper sides | 2 | 1.3124e-2 | 2.9961e-3 | 2.131 |
| | convection central, Γ = 0.1, gradients on x = 0 and x = 1 | 2 | 5.2682e-3 | 1.2303e-3 | 2.098 |
| | convection upwind, Γ = 0.005, gradients on the upper sides | 1 | 1.9726e-1 | 1.0168e-1 | 0.956 |
| | implicit Euler | 1 | 7.1918e-3 | 3.5714e-3 | 1.010 |
| | Crank–Nicolson | 2 | 1.1792e-4 | 2.9487e-5 | 2.000 |
| | classical Runge–Kutta, method of lines | 4 | 1.1943e-7 | 6.6240e-9 | 4.172 |
| `pde-grid`, f32 | the same, in order | | | | 2.090, 2.095, 2.010, 2.106, 2.011, 2.101, 2.116, 0.954, 1.010, 1.953; Runge–Kutta's errors within 10^-6 |
| `pde-polygons` | least-squares gradient | 1 | 7.5402e-2 | 3.7000e-2 | 1.027 |
| | Gauss's gradient, inconsistent here | | 4.3000e-1 | 4.3188e-1 | −0.006 |
| | diffusion, values on x = 0 and y = 1, gradients on x = 1 and y = 0 | 2 | 3.5189e-3 | 9.0723e-4 | 1.956 |
| | convection central, Γ = 0.1, u = (1, 0.5) | 2 | 4.2645e-3 | 1.1065e-3 | 1.946 |
| | convection upwind, Γ = 0.005 | 1 | 4.4854e-2 | 2.4589e-2 | 0.867 |
| | implicit Euler | 1 | 7.2242e-3 | 3.5920e-3 | 1.008 |
| | Crank–Nicolson | 2 | 1.2576e-4 | 3.1923e-5 | 1.978 |
| `pde-polyhedra` | diffusion, values on x = 0, y = 1 and z = 0, gradients on the others | 2 | 8.2626e-3 | 2.1772e-3 | 1.924 |
| | convection central, Γ = 0.1, u = (1, 0.5, 0.3) | 2 | 1.3432e-2 | 3.5349e-3 | 1.926 |
| | convection upwind, Γ = 0.02 | 1 | 7.2212e-2 | 3.7459e-2 | 0.947 |

Upwind convection reaches its order 1 only where its own error outweighs
the diffusion's of order 2, which is why its checks take a diffusivity
small against the flow; at Γ = 0.1 on the polyhedra it observes 0.70.

On a skewed mesh the diffusion's correction for non-orthogonality is
explicit, from the gradient of the field the system was assembled with, so
a steady problem is assembled and solved again from each solution: the
polygons take eight assemblies to reach the converged error and the
polyhedra six, starting from zero. Without the correction the error does
not fall with the mesh at all.
