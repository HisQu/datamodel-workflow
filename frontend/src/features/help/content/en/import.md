# Import documents

Documents come in through an import process schema, like any other work in DMW: it is used in a
Run, and a curator reviews the result before it becomes the corpus's new version.

## How an import runs {#how}

**Import** above the document list opens the import beside the page. It names the import
process schema used and its tool. A new project has one from the start: **Ingest text
documents** from the DMW library, with its tool `convert_text_documents`.

1. Choose **Local** or **Cloud**, the corpus, and what to import.
2. Press **Start**. The view becomes the import's Run.
3. In the Run, read what the converter found.
4. A curator of the corpus merges the result as the corpus's new version.

How documents are cut into segments follows the project's **Segmentation rules**, which the
process schema reads. Change them through a change set to fit your documents.

If **Start** is grey, the reason stands beside it: choose files, give an address, name the
corpus, or the project has no import process schema yet.

> [!NOTE/Changing the import]
> **Open the tool** shows how the tool works. To change it, edit it like any other item:
> the change is reviewed in a Run before it counts.

## From your PC {#local}

Drop a file or a folder on the drop zone, or click it to choose files or a folder. Then
pick the corpus, or name a new one.

- **One JSON Lines file** (`.jsonl`) is imported at once, as a new version of the corpus.
  Each line is one document: `{"key": "…", "text": "…", "metadata": {…}}`. Keys must be
  unique.
- **Text documents** are uploaded, and the import process schema converts them in a Run.

### What the folder must look like {#folder}

- **Formats:** TXT, Markdown, HTML, DOCX and PDF. Other files are skipped and listed in
  the findings you check in the Run.
- **Subfolders** are fine. Files are read in path order.
- **One document per file**, by default. The project's Segmentation rules can split a file
  into several documents instead, at headings, pages or a pattern.
- **Headings make sections.** A document is cut at Markdown headings (`#`, `##`, `###`),
  then into paragraphs. HTML and DOCX headings count as Markdown headings; a file without
  headings goes straight to paragraphs.
- **The path is the document's key**, such as `letters/1520-03.txt`. The folder's own name
  is not part of it. Upload the same folder again and changed files become new versions;
  rename a file and it becomes a new document.
- **Names** may have spaces and umlauts, but not `\`, `:` or control characters.

Each upload replaces what DMW holds for this corpus's uploads with the folder as it is now.
Documents already in the corpus stay until a curator removes them.

## From a Git repository {#cloud}

Give the repository's `https://` address, the corpus, and whether new commits are
imported **automatically** or **on request**. Under **Advanced** are the branch (`main`)
and how often DMW looks for new commits.

DMW keeps its own copy of the repository and only reads from the original. Each new commit
runs the import process schema in a Run and is reviewed, as for an upload. The connected
sources are listed on Documents, with **Update now**.

> [!NOTE/Private repositories]
> A private GitHub repository is read through your own GitHub connection: see
> [Connect GitHub](/help/github#private-repository). Other hosts' private repositories can't
> be fetched yet; import their files from your PC instead.
