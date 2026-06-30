import React, { useEffect, useState, useContext, useRef } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import { apiUrl } from "../config/api";
import AppButton from "../components/ui/AppButton";
import { useAuth } from "../auth/AuthContext"; 

/*
const inceptionHtml = async () => {
        const url = apiUrl("/inception/redirect");
        return fetch(url)
            .then((response) => {
                try {
                    if (!response.ok) {
                        throw new Error(`Response status: ${response.status}`);
                    };
                    return response.text()
                } catch (error: any) {
                console.error(error.message);
                } 
            });
        
    }

const InceptionRedirectWrapper: React.FC = () => {
    //useEffect(() => {
    //    inceptionHtml()
    //}, []);


    



        

        //const url = "http://mephisto.inf-ki.uni-jena.de:8080"
        //window.open(url, "_blank")
        //window.open(url, "_self")
    
    
    return (
        <div>{inceptionHtml()}</div>
    );
};
*/

function InceptionRedirectWrapper() {
    const [searchParams] = useSearchParams();
    const [html, setHTML] = useState({__html: ""});
    const { accessToken, fetchJSON } = useAuth();
    const accessTokenRef = useRef<string | null>(null);
    
    useEffect(() => {
        const token = searchParams.get("token");
        async function createMarkup() {
          const url = apiUrl("/inception/redirect");
          //const url = "http://mephisto.inf-ki.uni-jena.de:8080"
          /*
          const response = await fetch(url, {
            //headers: {Authorization: `Bearer ${accessToken}`},
            headers: {Authorization: `Bearer ${accessTokenRef.current}`},
            credentials: "include",
          });
          */
          const response = await fetchJSON(url)
          const backendHtmlString = await response.text()
    
           console.log(backendHtmlString)
            return {__html: backendHtmlString};
         }
         createMarkup().then(result => setHTML(result));
      }, []);
      
    
      return <div dangerouslySetInnerHTML={html} />;
    };

function InceptionRedirectWrapper2() {
    const url = apiUrl("/inception/redirect");
    
      
    
      return (
        <p>test</p>
      )
}
    
    

export default InceptionRedirectWrapper