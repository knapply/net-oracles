## What is a defect, a limitation or a convention {#rule}

A finding is judged by two texts: the published definition of the measure and the tool's own documentation. The questions are asked in this order, and the first that applies decides.

1. **Does the documentation describe the behaviour, or, where it is silent, is it another reading in use?** Then it is a *convention*, also where the published definition reads otherwise: a documented formula, a factor that is the same for every node, what a self-loop counts for, a value for 0 / 0. Where the documentation says two things, a value that follows one of them is a convention, and the finding quotes both.
2. **Does the input or the precision lie outside what the documentation or the definition covers?** Then it is a *limitation*, whether the tool refuses the input or accepts it without a word.
   - *A missing input check* is a limitation: negative lengths for a method that needs lengths of 0 or more, a negative cycle, sets that overlap where a partition is asked for.
   - *Self-loops and parallel edges* are outside where the documentation says so or the measure is defined for simple graphs only. Where the tool's graphs support them and the page of the function does not exclude them, they are covered.
   - *Rounding* is a limitation where the digits lost are those that the ordinary method in double precision loses on such an input, or that a documented tolerance, step limit or stopping rule leaves.
   - *A limit of a library underneath* is a limitation where the tool returns the library's result unchanged and the library alone gives the same; the finding names the library.
3. **Otherwise it is a** *defect*: on an input that both texts cover the tool fails, does not return, or gives a value that is wrong under each of them. This includes
   - a value that contradicts the tool's own documentation, even where another reading would explain it;
   - a result that depends on the order of the nodes, the way the function is called or nodes that play no part, whatever a loop or a parallel edge counts for;
   - rounding that decides a yes or no and so gives a value far from the right one on an ordinary input (whether two paths tie, whether an eigenvalue is 0, whether a node has a vote left), and rounding from a step the method does not need.

A defect has a program that shows it, printed below with its output, and a line that says who is affected. The program prints what the tool returns: where a value is missing it must not print one of its own.
