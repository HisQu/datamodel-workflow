# Connect GitHub

Connect GitHub to import the private repositories you choose. The connection belongs to you.

## What the connection is {#what}

- **It is yours.** One per person, made under **Connections** in your profile.
  Nobody else uses it or inherits it, not even your project.
- **It uses DMW's GitHub App,** the free way GitHub offers. The App may only read
  the contents of the repositories you install it on. It never writes to
  GitHub.
- **Your tokens stay encrypted on the server.** DMW uses them only to fetch. They
  never appear in your browser, in a Run, to an agent or on a
  DMW Connector.
- **Every fetch is checked again:** that you are still connected, may still manage
  curation in the project, and can still read the repository. Otherwise nothing new
  comes in.

## Connect {#connect}

1. Open your profile and, under **Connections**, choose **Connect GitHub**.
2. GitHub asks whether you allow DMW's App. You come back to your profile, which shows
   "Connected as" and your GitHub name.
3. Choose **Install DMW's App on repositories**, and there only the repositories DMW
   should read. DMW sees nothing else.

If the row says "Not set up on this server.", your installation has not set up the App
yet. Ask your administrator.

## Import a private repository {#private-repository}

1. Under **Documents**, choose **Import** and then **Cloud**.
2. Enter the repository's `https://github.com/…` address. DMW checks it at once. For
   a private repository it says what is missing: connect GitHub, install the App on that
   repository, or connect again.
3. Confirm that everyone in the project may read what DMW copies, history included. The
   copy follows the project's permissions; whether you share that is your decision.
4. Choose **Connect and run the import**. Each new commit is fetched through your connection
   and imported in a Run, as for a public repository; see
   [Import documents](/help/import#cloud).

## Disconnect {#disconnect}

**Disconnect** under **Connections** ends the connection at once: sources you imported
through it are not fetched any more. What DMW has already copied stays in the project.

DMW also withdraws its access at GitHub. If GitHub does not confirm this, the
profile says so; then remove DMW's App yourself in your GitHub settings under
**Applications**.

If GitHub no longer accepts the connection, the row says so. Choose **Connect GitHub
again** so that fetching goes on.

> [!NOTE/Later]
> Today a connection belongs to one person. Whether a project may have a lasting grant of
> its own is still to be decided, and more providers will follow.
