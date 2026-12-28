window.AdminAccess = (async()=>{
  const c=await Transit.db();
  const {data,error}=await c.auth.getSession();
  if(error)throw error;
  const session=data.session;
  if(session?.user.app_metadata?.role==="admin"){
    const logout=document.createElement("button");
    logout.type="button";
    logout.textContent="로그아웃";
    logout.onclick=async()=>{await c.auth.signOut();location.reload();};
    (document.querySelector("header")||document.body).prepend(logout);
    return c;
  }
  const dialog=document.createElement("dialog");
  dialog.innerHTML='<form><h2>관리자 로그인</h2><label>이메일 <input name="email" type="email" autocomplete="username" required></label><label>비밀번호 <input name="password" type="password" autocomplete="current-password" required></label><button>로그인</button><p role="status"></p></form>';
  document.body.append(dialog);
  dialog.addEventListener("cancel",event=>event.preventDefault());
  dialog.showModal();
  return new Promise(resolve=>{
    const form=dialog.querySelector("form");
    form.onsubmit=async event=>{
      event.preventDefault();
      const button=form.querySelector("button");
      button.disabled=true;
      try {
        const result=await c.auth.signInWithPassword({email:form.elements.email.value,password:form.elements.password.value});
        if(result.error)throw result.error;
        if(result.data.user?.app_metadata?.role!=="admin"){
          await c.auth.signOut();
          throw new Error("관리자 권한이 필요합니다.");
        }
        dialog.remove();
        location.reload();
        resolve(c);
      }catch(error){form.querySelector("p").textContent=error.message;}
      finally{button.disabled=false;}
    };
  });
})();
