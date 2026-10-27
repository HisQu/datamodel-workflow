# Run on many documents

A **batch** applies one Workflow to many documents. Each document becomes an ordinary Thread,
run on your connector.

## Try it on one document first {#try}

Run the Workflow on one document in a Thread. When the result is right, start the batch from
that Thread, so it runs exactly that Workflow version.

## Start a batch {#start}

In the Thread, choose **More → Run on many documents**:

1. Choose the documents: the whole corpus, chosen keys, or a metadata value.
2. Press **Show what it runs on** and check the list.
3. Set how many run **At once**, what happens to **Steps that need a person**, and how results
   are grouped into change sets.
4. Press **Start the batch**.

## Follow a batch {#follow}

The batch page shows each document's state, the tokens used, and a link to its Thread. If
your PC goes offline, the batch pauses and resumes later, without paying for any call twice.

Steps that need a person wait in each document's Thread, under **Waiting for you**.
