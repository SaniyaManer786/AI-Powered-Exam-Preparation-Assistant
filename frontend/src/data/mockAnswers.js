export const demoNotice = 'Illustrative demo answers generated locally. No RAG or LLM was used.'

const answer = (id, marks, intro, sections, diagram) => ({ id, marks, intro, sections, diagram })

export const mockAnswers = [
  answer(
    'A1',
    8,
    'The system is best understood as a set of cooperating components that accept input, process it and produce useful output.',
    [
      {
        heading: '1. Overview',
        points: [
          'The architecture describes the main building blocks and the way data moves between them.',
          'Each block has a clearly defined responsibility so that the design remains easy to extend.',
          'A labelled diagram is useful for showing the flow and the boundaries between blocks.',
        ],
      },
      {
        heading: '2. Main components',
        points: [
          'Input layer: collects raw data from the user or another system.',
          'Processing layer: performs validation, transformation and core logic.',
          'Storage layer: keeps the processed information available for later use.',
          'Output layer: presents the result in a readable form.',
        ],
      },
      {
        heading: '3. Working flow',
        points: [
          'Data enters through the input layer and is checked for correctness.',
          'The processing layer converts it into the required format.',
          'Results are stored or returned directly to the output layer.',
        ],
      },
      {
        heading: '4. Advantages',
        points: [
          'Modular structure makes maintenance simpler.',
          'Clear interfaces allow individual blocks to be replaced independently.',
          'The same pattern can be reused for similar problems.',
        ],
      },
    ],
    ['Input', 'Processing', 'Storage', 'Output'],
  ),
  answer(
    'A2',
    5,
    'The working principle is based on accepting an input, applying a defined rule or sequence of operations and producing a predictable result.',
    [
      {
        heading: '1. Principle',
        points: [
          'A well-defined sequence of steps converts the given input into the desired output.',
          'The same input under the same conditions always produces the same result.',
        ],
      },
      {
        heading: '2. Advantages and limitations',
        points: [
          'Advantage: simple to understand and easy to implement.',
          'Advantage: results can be verified against expected output.',
          'Limitation: performance may reduce when the input size becomes very large.',
        ],
      },
    ],
    null,
  ),
  answer(
    'A3',
    5,
    'Both approaches aim to solve a similar problem, but they differ in complexity, resource use and the type of output they produce.',
    [
      {
        heading: '1. Comparison',
        points: [
          'Approach A emphasises simplicity and fast execution.',
          'Approach B emphasises flexibility and better handling of varied inputs.',
          'Approach A is preferred for small, stable problems.',
          'Approach B is preferred when the problem is likely to change over time.',
        ],
      },
      {
        heading: '2. Example',
        points: [
          'For a fixed calculation, Approach A gives the answer directly.',
          'For changing requirements, Approach B avoids frequent redesign.',
        ],
      },
    ],
    null,
  ),
  answer(
    'A4',
    3,
    'The theorem provides a formal relationship that can be used to simplify analysis and justify a solution.',
    [
      {
        heading: '1. Statement and meaning',
        points: [
          'It relates the given quantities under stated assumptions.',
          'The assumptions must be checked before applying the result.',
        ],
      },
      {
        heading: '2. Application',
        points: ['One common engineering use is to estimate behaviour without running a full experiment.'],
      },
    ],
    null,
  ),
  answer(
    'A5',
    10,
    'A numerical answer is accepted only when the method, substitution and final interpretation are all shown clearly.',
    [
      {
        heading: '1. Given data',
        points: [
          'Identify every value supplied in the problem and note its unit.',
          'Convert all values to a consistent unit system before substitution.',
        ],
      },
      {
        heading: '2. Method',
        points: [
          'Write the governing formula.',
          'Substitute the given values step by step.',
          'Simplify carefully and retain the correct number of significant figures.',
        ],
      },
      {
        heading: '3. Result and interpretation',
        points: [
          'State the final answer with its unit.',
          'Check whether the magnitude is physically reasonable.',
          'Mention one possible source of error in the calculation or measurement.',
        ],
      },
      {
        heading: '4. Worked pattern',
        points: [
          'Formula: result = input x conversion factor.',
          'Substitute the values from the question.',
          'Compare the answer with the expected range.',
        ],
      },
    ],
    null,
  ),
  answer(
    'A6',
    3,
    'Engineering concepts become useful when they are connected to a practical situation that students can recognise.',
    [
      {
        heading: '1. Short note',
        points: [
          'The concept is used to organise information and reduce repeated effort.',
          'It supports better decisions when resources are limited.',
        ],
      },
      {
        heading: '2. Example',
        points: ['A simple scheduling task can be improved by applying the same idea systematically.'],
      },
    ],
    null,
  ),
  answer(
    'B1',
    5,
    'A flowchart presents the procedure as a sequence of visual steps with clear decision points.',
    [
      {
        heading: '1. Flowchart steps',
        points: [
          'Start the process and read the input.',
          'Check whether the input is valid.',
          'Process the input and store the intermediate result.',
          'Display the final result and stop.',
        ],
      },
      {
        heading: '2. Explanation',
        points: [
          'Diamonds represent decisions and rectangles represent processing steps.',
          'Arrows show the order in which the steps are carried out.',
        ],
      },
    ],
    ['Start', 'Read input', 'Process', 'Show result'],
  ),
  answer(
    'B2',
    8,
    'A case study connects the theory to a situation in which the concept produces an observable benefit.',
    [
      {
        heading: '1. Case context',
        points: [
          'A small organisation needs to handle repeated requests with limited staff.',
          'The existing manual process is slow and produces inconsistent results.',
        ],
      },
      {
        heading: '2. Application of the concept',
        points: [
          'The concept is used to structure the requests and identify patterns.',
          'Repeated cases are handled with a standard response.',
          'Unusual cases are escalated for manual review.',
        ],
      },
      {
        heading: '3. Outcome',
        points: [
          'Processing time is reduced.',
          'Quality becomes more consistent.',
          'Records are easier to audit.',
        ],
      },
    ],
    null,
  ),
  answer(
    'B3',
    3,
    'Clear terminology helps in reading technical material and in describing the topic precisely.',
    [
      {
        heading: '1. Key terms',
        points: [
          'Term one: the basic object being studied.',
          'Term two: the operation performed on that object.',
          'Term three: the result produced after the operation.',
        ],
      },
    ],
    null,
  ),
  answer(
    'B4',
    10,
    'A balanced discussion considers both the present usefulness of the technique and the conditions under which it may improve.',
    [
      {
        heading: '1. Advantages',
        points: [
          'Improves consistency in repeated work.',
          'Reduces manual effort and saves time.',
          'Supports better documentation of decisions.',
        ],
      },
      {
        heading: '2. Limitations',
        points: [
          'Requires careful setup before use.',
          'Results depend on the quality of input information.',
          'May need periodic review as requirements change.',
        ],
      },
      {
        heading: '3. Future scope',
        points: [
          'Integration with better data sources can improve accuracy.',
          'Automation can reduce the time needed for routine checks.',
          'The technique can be extended to related problem areas.',
        ],
      },
      {
        heading: '4. Conclusion',
        points: ['The technique is useful when applied with clear assumptions and regular validation.'],
      },
    ],
    null,
  ),
]

export function getAnswerById(id) {
  return mockAnswers.find((item) => item.id === id)
}

export function getAnswersForIds(ids) {
  return ids.map(getAnswerById).filter(Boolean)
}
