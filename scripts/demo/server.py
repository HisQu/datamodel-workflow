import os, sys, time, threading, asyncio
from pathlib import Path


def application(root):
    """The demo's app, built by the server's one owner of that job (`dmw.entry_point`), so it
    installs the DMW library (ADR-0037) like every other start. The library's seed folder is
    relative to the server's folder, while demo.ps1 starts this in the checkout's root."""
    from dmw.entry_point import build_application
    from dmw.kernel.config import load_settings
    settings = load_settings(local_configuration_file=root/'dmw.local.toml')
    seed = Path(__file__).resolve().parents[2]/'server'/settings.server.dmw_library_seed_directory
    server = settings.server.model_copy(update={'dmw_library_seed_directory': seed})
    return build_application(settings.model_copy(update={'server': server}))


def main():
    S=Path(os.environ.get('DMW_DEMO_ROOT', r'C:\Users\Johannes\Documents\DMW\.local\demo\ready'))
    (S/'server.pid').write_text(str(os.getpid()))
    R=Path(r'C:\Users\Johannes\Documents\DMW\.local\wt\demo-rehearsal')
    sys.path.insert(0,str(R/'server'))
    for k in list(os.environ):
        if k.startswith('DMW_'): del os.environ[k]
    os.environ['DMW_LOCAL_CONFIGURATION_FILE']=str(S/'dmw.local.toml')
    import uvicorn
    from tests.source_control.live_git import _Server
    server=_Server(uvicorn.Config(application(S),host='127.0.0.1',port=8086,log_level='warning'))
    t=threading.Thread(target=server.run,daemon=True)
    t.start()
    stop_file=S/f'server-{os.getpid()}.stop'
    stop_file.unlink(missing_ok=True)
    try:
        while t.is_alive():
            f=S/'confirm-email.command'
            if '--allow-email-confirmation' in sys.argv and f.exists() and server.started:
                email=f.read_text().strip(); f.unlink()
                resources=server.lifespan.state['application_resources']
                asyncio.run_coroutine_threadsafe(resources.accounts.email_outbox.wait_until_sent(),server.loop).result(30)
                from urllib.parse import urlsplit,parse_qs
                import httpx2
                mail=next(m for m in reversed(resources.accounts.email_sender.recorded) if m.to==email)
                token=parse_qs(urlsplit(mail.link).query)['token'][0]
                r=httpx2.post('http://127.0.0.1:8086/api/accounts/email-verifications/confirmation',json={'token':token})
                (S/'confirm-email.result').write_text(str(r.status_code))
            if stop_file.exists():
                stop_file.unlink(); server.should_exit=True; break
            time.sleep(.2)
    finally:
        server.should_exit=True; t.join(30)


if __name__ == '__main__':
    main()
