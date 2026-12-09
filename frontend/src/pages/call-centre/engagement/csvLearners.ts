/** Reading an imported learner list: a CSV or Excel file with a name column and an email column (or first and last
 * name columns). */

export type ImportedRow = { name: string; email: string };

/** The cells of a CSV text: commas or semicolons, quoted cells with "" inside, any line ending, a leading BOM. */
export function parseCsv(text: string): string[][] {
  const source = text.replace(/^﻿/, '');
  const firstLine = source.split(/\r?\n/, 1)[0] || '';
  const separator = (firstLine.match(/;/g) || []).length > (firstLine.match(/,/g) || []).length ? ';' : ',';
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = '';
  let quoted = false;
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index];
    if (quoted) {
      if (char === '"' && source[index + 1] === '"') { cell += '"'; index += 1; }
      else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"') quoted = true;
    else if (char === separator) { row.push(cell); cell = ''; }
    else if (char === '\n' || char === '\r') {
      if (char === '\r' && source[index + 1] === '\n') index += 1;
      row.push(cell);
      rows.push(row);
      row = [];
      cell = '';
    } else cell += char;
  }
  row.push(cell);
  rows.push(row);
  return rows.filter(cells => cells.some(value => value.trim()));
}

/** The file's text as CSV: an Excel workbook's first sheet is turned into CSV (the reader loads only when needed). */
export async function fileText(file: File): Promise<string> {
  if (!/\.(xlsx|xls|xlsm|ods)$/i.test(file.name)) return file.text();
  const XLSX = await import('xlsx');
  const workbook = XLSX.read(await file.arrayBuffer(), { type: 'array' });
  const sheet = workbook.Sheets[workbook.SheetNames[0]];
  if (!sheet) throw new Error('The workbook has no sheets.');
  return XLSX.utils.sheet_to_csv(sheet, { blankrows: false });
}

const clean = (value: string) => value.trim().toLowerCase().replace(/[^a-z]/g, '');

/** The learners of the file, by its header row; throws when it has no email or name column. */
export function importedLearners(text: string): ImportedRow[] {
  const [header, ...rows] = parseCsv(text);
  if (!header) throw new Error('The file is empty.');
  const columns = header.map(clean);
  const find = (...names: string[]) => columns.findIndex(column => names.includes(column));
  const email = find('email', 'emailaddress', 'learneremail', 'learneremailaddress', 'mail');
  const name = find('name', 'fullname', 'learnername', 'learner', 'learnerfullname');
  const first = find('firstname', 'forename', 'givenname');
  const last = find('lastname', 'surname', 'familyname');
  if (email < 0 && name < 0 && first < 0) throw new Error('The file needs a header row with a Name column and an Email column.');
  const cell = (cells: string[], index: number) => (index >= 0 ? cells[index] || '' : '').trim();
  return rows.map(cells => ({
    email: cell(cells, email),
    name: name >= 0 ? cell(cells, name) : [cell(cells, first), cell(cells, last)].filter(Boolean).join(' '),
  })).filter(row => row.email || row.name);
}
